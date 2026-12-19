# core/fpga.py
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from typing import Any, Dict, List

from jinja2 import Environment, FileSystemLoader

CURRENT_DIR: str = os.getcwd()

from core import (
    CONSTRAINTS_DIR,
    TEMPLATES_DIR,
    ImplementationFlow,
    run_cmd,
    write_template_to_file,
)
from core.board_defines import (
    DEFINES_BY_BOARD,
    GOWIN_BOARDS,
    SUPPORTED_BOARDS,
    VIVADO_BOARDS,
    YOSYS_BOARDS,
)
from core.log import print_blue, print_green, print_red, print_yellow

TOOLCHAINS_INSTALL_PATH = {
    'vivado': os.getenv('VIVADO_INSTALL_PATH', ''),
    'yosys': os.getenv('YOSYS_INSTALL_PATH', ''),
    'gowin': os.getenv('GOWIN_INSTALL_PATH', ''),
}


def _tcl_word(value: str) -> str:
    """Quote one argument for a Tcl list without expanding path contents."""
    escaped = (str(value).replace('\\', '\\\\').replace('"', '\\"')
               .replace('$', '\\$').replace('[', '\\[')
               .replace('\n', '\\n').replace('\r', '\\r'))
    return f'"{escaped}"'


def _observed_yosys_mapping(log_path: str) -> str | None:
    """Return the last mapper actually entered by this Yosys invocation."""
    observed = None
    try:
        with open(log_path, encoding='utf-8', errors='replace') as stream:
            for line in stream:
                if 'Executing ABC9_EXE pass' in line:
                    observed = 'abc9'
                elif re.search(r'Executing ABC pass\b', line):
                    observed = 'abc'
    except OSError:
        pass
    return observed


def _slang_yosys_bin() -> str | None:
    """The `yosys` that ships the `slang` frontend plugin, or None.

    The `slang` plugin lives in the RV-Bench toolchain's `oss-cad-suite`
    (`share/yosys/plugins/slang.so`), which is also the `yosys` that pairs
    with the GHDL plugin.  The system `yosys` is a different build and cannot
    load that plugin.  Look for the same layouts `_yosys_for_ghdl` uses
    (core/vhdl.py), so the fallback works whether or not the shell sourced
    `env.sh`.
    """
    candidates = [
        os.environ.get('RVBENCH_TOOLCHAIN_DIR'),
        os.path.join(os.path.dirname(__file__), '..', '..', '..', 'toolchain'),
        os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'oss-cad-suite'),
        '/eda/oss-cad-suite',
    ]
    for root in candidates:
        if not root:
            continue
        candidate = os.path.join(root, 'oss-cad-suite', 'bin', 'yosys')
        if not os.path.isfile(candidate):
            candidate = os.path.join(root, 'bin', 'yosys')
        if os.path.isfile(candidate):
            plugin = os.path.join(
                os.path.dirname(candidate), '..', 'share', 'yosys', 'plugins',
                'slang.so',
            )
            if os.path.isfile(plugin):
                return candidate
    return None


def _mapped_top_cell_count(path: str, top: str) -> int:
    """Count cells in the selected mapped top, never helper library modules."""
    with open(path, encoding='utf-8') as stream:
        document = json.load(stream)
    modules = document.get('modules')
    module = modules.get(top) if isinstance(modules, dict) else None
    cells = module.get('cells') if isinstance(module, dict) else None
    if not isinstance(cells, dict):
        raise ValueError(f'missing_mapped_top: {top}')
    return len(cells)


def _record_port_netlist(mapped_path: str, top: str, constraint_path: str,
                         output_path: str, map_path: str) -> str:
    """Copy a mapped netlist with only VHDL record-field port labels escaped.

    Yosys connectivity uses bit IDs, so renaming top-level port keys leaves
    the circuit unchanged. Some nextpnr JSON writers parse brackets in port
    labels as numeric bus indices and abort on VHDL field names such as
    ``ahbi[hgrant]``. Keep the original mapped netlist and an exact map.
    """
    with open(mapped_path, 'rb') as stream:
        raw = stream.read()
    document = json.loads(raw)
    modules = document.get('modules')
    module = modules.get(top) if isinstance(modules, dict) else None
    ports = module.get('ports') if isinstance(module, dict) else None
    if not isinstance(ports, dict):
        raise ValueError(f'missing_mapped_top: {top}')
    with open(constraint_path, encoding='utf-8') as stream:
        constraint = stream.read()
    renamed: dict[str, str] = {}
    selected: dict[str, Any] = {}
    for name, value in ports.items():
        safe = re.sub(r'\[([A-Za-z_][A-Za-z0-9_]*)\]', r'__field_\1__', name)
        if re.search(r'\[[^0-9\]]+\]', safe):
            raise ValueError(f'unsupported_record_port: {name}')
        if safe in selected:
            raise ValueError(f'colliding_record_port: {name}')
        if safe != name:
            if name in constraint:
                raise ValueError(f'constrained_record_port: {name}')
            renamed[name] = safe
        selected[safe] = value
    if not renamed:
        raise ValueError('no_record_ports_to_normalize')
    module['ports'] = selected
    encoded = (json.dumps(document, separators=(',', ':')) + '\n').encode()
    with open(output_path, 'wb') as stream:
        stream.write(encoded)
    record = {'schema_version': 1, 'top': top,
              'source_sha256': hashlib.sha256(raw).hexdigest(),
              'normalized_sha256': hashlib.sha256(encoded).hexdigest(),
              'port_names': renamed}
    with open(map_path, 'w', encoding='utf-8') as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write('\n')
    return output_path


# -------------------------
# Helpers
# -------------------------
# RV-Bench local addition (not upstream): `synth_ecp5` prints the cell
# counts in its "Number of cells" block, keyed by the ECP5 cell name
# (`LUT4`, `TRELLIS_FF`, ...).  The board's resource budget is keyed by
# nextpnr's resource name (`TRELLIS_COMB`, ...), so the two have to be
# mapped.  A `LUT4` cell is one `TRELLIS_COMB`; the `CCU2C`/`PFUMX`/
# `L6MUX21` cells are not counted as a separate resource, they are packed
# into the same `TRELLIS_COMB` fabric, so they are not mapped here.
_SYNTH_ECP5_CELL_MAP = {
    'LUT4': 'TRELLIS_COMB',
    'TRELLIS_FF': 'TRELLIS_FF',
    'DP16KD': 'DP16KD',
    'TRELLIS_IO': 'TRELLIS_IO',
    'MULT18X18D': 'MULT18X18D',
    'ALU54B': 'ALU54B',
    'TRELLIS_RAMW': 'TRELLIS_RAMW',
}


def _parse_synth_ecp5_utilization(
    log_path: str, technology: str
) -> Dict[str, Dict[str, int]]:
    """Read final ECP5 cell counts from older and newer Yosys stat formats.

    Used when the nextpnr place-and-route report is missing: a design that
    does not fit or misses timing still leaves a complete synthesis
    utilisation, which is enough to say how much of the board it would
    occupy.  The board's `resources` budget supplies the "available" side.
    """
    budget: Dict[str, int] = YOSYS_BOARDS.get(technology, {}).get(
        'resources', {}
    )
    utilization: Dict[str, Dict[str, int]] = {}
    stat_format: str | None = None
    try:
        with open(log_path, 'r', errors='replace') as log:
            for line in log:
                if 'Number of cells:' in line:
                    stat_format = 'cell-first'
                    utilization = {}
                    continue
                if line.startswith('=== ') and line.rstrip().endswith(' ==='):
                    stat_format = 'count-first'
                    utilization = {}
                    continue
                if stat_format is None:
                    continue
                if stat_format == 'cell-first':
                    match = re.match(r'^\s+([A-Za-z0-9_]+)\s+(\d+)\s*$', line)
                    cell, count = (match.group(1), int(match.group(2))) if match else ('', 0)
                else:
                    match = re.match(r'^\s+(\d+)\s+([A-Za-z0-9_]+)\s*$', line)
                    cell, count = (match.group(2), int(match.group(1))) if match else ('', 0)
                if match is None:
                    # A blank line or a non-cell line ends the block.
                    if line.strip() and not line.startswith(' '):
                        stat_format = None
                    continue
                resource = _SYNTH_ECP5_CELL_MAP.get(cell)
                if resource is not None:
                    utilization[resource] = {
                        'used': count,
                        'available': budget.get(resource, 0),
                    }
    except OSError:
        return {}
    return utilization


def write_defines(
    board_name: str, filename: str = 'processor_ci_defines.vh'
) -> None:
    if board_name not in DEFINES_BY_BOARD:
        raise ValueError(f"Board '{board_name}' not found.")

    with open(filename, 'w') as f:
        f.write(DEFINES_BY_BOARD[board_name])

    print_green(f"File '{filename}' generated for board: '{board_name}'.")


# -------------------------
# Vivado Flow
# -------------------------
class VivadoFlow(ImplementationFlow):
    def generate_project(self) -> None:
        print_blue(f"Running Vivado flow for board: '{self.technology}'")

        shared_verilog_unit = getattr(self, 'vivado_shared_verilog_unit', False)
        vhdl_libraries = getattr(self, 'vivado_vhdl_libraries', None)
        vhdl_standard = getattr(self, 'vivado_vhdl_standard', '08')
        merged_path = None
        if shared_verilog_unit:
            merged_path = os.path.abspath('vivado_merged.sv')
            for path in self.project_files:
                if any(char in path for char in ('"', '\\', '\n', '\r')):
                    raise ValueError('unsupported Vivado merged source path')
            with open(merged_path, 'w', encoding='utf-8') as stream:
                for path in self.project_files:
                    stream.write(f'`include "{os.path.abspath(path)}"\n')

        constraints: str = (
            f'{CONSTRAINTS_DIR}/{self.technology}.xdc'
            if self.constraint_file == 'default'
            else os.path.abspath(self.constraint_file)
        )

        context: Dict[str, Any] = {
            'sources': [
                {'path': _tcl_word(path), 'extension': os.path.splitext(path)[1].lower(),
                 'library': _tcl_word(vhdl_libraries[os.path.abspath(path)])
                 if vhdl_libraries and os.path.splitext(path)[1].lower() in {'.vhd', '.vhdl'}
                 else None}
                for path in self.project_files
            ],
            'shared_verilog_unit': shared_verilog_unit,
            'shared_verilog_path': _tcl_word(merged_path) if merged_path else None,
            'constraints': _tcl_word(constraints),
            'top_module': _tcl_word(self.top_module),
            'fpga_part': _tcl_word(VIVADO_BOARDS[self.technology]['part']),
            'prefix': VIVADO_BOARDS[self.technology]['prefix'],
            'include_dirs': [_tcl_word(path) for path in self.include_dirs],
            'systemverilog': self.vivado_systemverilog,
            'vhdl2008': vhdl_standard == '08',
            'defines': [_tcl_word(item) for item in getattr(self, 'defines', [])],
            'top_params': [_tcl_word(item) for item in getattr(self, 'top_params', [])],
            # RV-Bench local patch: metrics-only runs skip the bitstream step.
            'bitstream': self.bitstream,
        }

        write_template_to_file(
            self.env, 'vivado.j2', context, 'vivado_project.tcl'
        )
        os.makedirs('reports', exist_ok=True)
        print_green(f"Vivado project files generated for '{self.technology}'")

    def run_tool(self) -> None:
        vivado_path = TOOLCHAINS_INSTALL_PATH.get('vivado', '')
        vivado_bin = os.path.join(vivado_path, 'vivado') or 'vivado'

        run_cmd(
            [
                vivado_bin,
                '-mode',
                'batch',
                '-nolog',
                '-nojournal',
                '-source',
                'vivado_project.tcl',
            ]
        )

    def clean(self) -> None:
        run_cmd(
            [
                'rm',
                '-rf',
                'build',
                'reports',
                '*.jou',
                '*.log',
                '.Xil',
                '*.bit',
            ]
        )

    def report(self, report_path: str = 'reports') -> None:
        timing_file = os.path.join(
            "reports", f'{self.technology}_timing.rpt'
        )
        power_file = os.path.join(
            "reports", f'{self.technology}_power.rpt'
        )
        util_file_xml = os.path.join("reports", f'{self.technology}_utilization.xml')
        if not os.path.exists(util_file_xml):
            util_file_xml = os.path.join(
                "reports", f'{self.technology}_synthesis_utilization.xml'
            )
        csv_file = os.path.join(report_path, f'{self.technology}_report.csv')

        # RV-Bench local patch (not upstream): YosysFlow.report() already
        # creates this directory; VivadoFlow's did not, so a hardware run
        # that completed synthesis and bitstream still died at report() with
        # FileNotFoundError because --report-path pointed at a directory
        # nothing had created. The Tcl's own reports/ lives in the cwd, but
        # --report-path is a separate, caller-supplied directory.
        os.makedirs(report_path, exist_ok=True)
        stage_file = os.path.join("reports", f"{self.technology}_metrics_stage.txt")
        if os.path.isfile(stage_file):
            destination = os.path.join(report_path, os.path.basename(stage_file))
            if os.path.realpath(stage_file) != os.path.realpath(destination):
                shutil.copy2(stage_file, destination)
        if os.path.isfile(util_file_xml):
            destination = os.path.join(report_path, os.path.basename(util_file_xml))
            if os.path.realpath(util_file_xml) != os.path.realpath(destination):
                shutil.copy2(util_file_xml, destination)

        # --- PARSE DESIGN TIMING SUMMARY for WNS ---
        wns_ns = 0.0
        if os.path.exists(timing_file):
            with open(timing_file, 'r') as f:
                content = f.read()
                # WNS é o primeiro número da tabela de Design Timing Summary
                wns_match = re.search(
                    r'^\s*([-+]?[0-9]*\.?[0-9]+)\s+[-+]?[0-9]*\.?[0-9]+',
                    content,
                    re.MULTILINE,
                )
                if wns_match:
                    try:
                        wns_ns = float(wns_match.group(1))
                    except ValueError:
                        wns_ns = 0.0

        # --- PARSE CLOCK SUMMARY and calculate FMAX using WNS ---
        fmax: Dict[str, float] = {}
        if os.path.exists(timing_file):
            with open(timing_file, 'r') as f:
                content = f.read()
                # Regex para pegar Clock e Period(ns)
                clock_matches = re.findall(
                    r'^\s*(\S+)\s+\{[^\}]*\}\s+([0-9]*\.?[0-9]+)\s+[0-9]*\.?[0-9]+\s*$',
                    content,
                    re.MULTILINE,
                )
                for clk, period_str in clock_matches:
                    try:
                        period_ns = float(period_str)
                        effective_period = period_ns - wns_ns
                        if effective_period > 0:
                            fmax[clk] = 1000.0 / effective_period  # MHz
                    except ValueError:
                        continue

        # --- PARSE POWER SUMMARY for Dynamic and Device Static ---
        dynamic_w = 0.0
        device_static_w = 0.0
        if os.path.exists(power_file):
            with open(power_file, 'r') as f:
                content = f.read()
                dynamic_match = re.search(r'Dynamic \(W\)\s*\|\s*([0-9]*\.?[0-9]+)', content)
                if dynamic_match:
                    dynamic_w = float(dynamic_match.group(1))
                device_static_match = re.search(r'Device Static \(W\)\s*\|\s*([0-9]*\.?[0-9]+)', content)
                if device_static_match:
                    device_static_w = float(device_static_match.group(1))

        # --- PARSE RESOURCE UTILIZATION XML ---
        resources: Dict[str, int] = {}
        if os.path.exists(util_file_xml):
            tree = ET.parse(util_file_xml)
            root = tree.getroot()

            for section in root.findall('.//section'):
                for table in section.findall('.//table'):
                    for row in table.findall('tablerow'):
                        cells = row.findall('tablecell')
                        if not cells:
                            continue
                        instance_name = cells[0].attrib.get('contents', '')
                        if instance_name != root.attrib.get('designname', ''):
                            continue  # use the actual design top, not a literal "top"
                        if len(cells) < 10:
                            continue
                        # mapeia colunas para recursos
                        res_map = {
                            'Total LUTs': int(
                                cells[2].attrib.get('contents', '0')
                            ),
                            'Logic LUTs': int(
                                cells[3].attrib.get('contents', '0')
                            ),
                            'LUTRAMs': int(
                                cells[4].attrib.get('contents', '0')
                            ),
                            'SRLs': int(cells[5].attrib.get('contents', '0')),
                            'FFs': int(cells[6].attrib.get('contents', '0')),
                            'RAMB36': int(
                                cells[7].attrib.get('contents', '0')
                            ),
                            'RAMB18': int(
                                cells[8].attrib.get('contents', '0')
                            ),
                            'DSP Blocks': int(
                                cells[9].attrib.get('contents', '0')
                            ),
                        }
                        resources.update(res_map)
                        break  # achou "top", não precisa mais

        # --- PRINT FLOW SUMMARY ---
        print_blue('=' * 60)
        print_blue(f' Vivado Flow Summary for board: {self.technology}')
        print_blue('=' * 60)

        # FMAX
        print_green('\nClock Frequency (Fmax):')
        if fmax:
            for clk, freq in fmax.items():
                print(f'  {clk:<20} {freq:8.2f} MHz')
        else:
            print_yellow('  No clock info found.')

        # RESOURCE USAGE
        print_green('\nResource Utilization (top-level):')
        print(f"{'Resource':<15} {'Used':>8}")
        print('-' * 30)
        for res, used in resources.items():
            print(f'{res:<15} {used:8}')

        # --- PRINT POWER SUMMARY ---
        print('-' * 30)
        print_green('Power Summary:')
        print(f'Dynamic Power (W)      : {dynamic_w}')
        print(f'Device Static Power (W): {device_static_w}')

        print_blue('=' * 60)
        print_green('Flow summary generated successfully')

        # --- WRITE CSV ---
        with open(csv_file, 'w', newline='') as csvf:
            writer = csv.writer(csvf)
            writer.writerow(['Type', 'Name', 'Value'])
            # FMAX
            for clk, freq in fmax.items():
                writer.writerow(['FMAX (MHz)', clk, f'{freq:.2f}'])
            # Resources
            for res, used in resources.items():
                writer.writerow(['Resource', res, str(used)])

        # --- WRITE CSV --- (adicionar ao final da escrita)
        with open(csv_file, 'a', newline='') as csvf:  # 'a' para adicionar
            writer = csv.writer(csvf)
            writer.writerow(['Power', 'Dynamic (W)', f'{dynamic_w:.3f}'])
            writer.writerow(['Power', 'Device Static (W)', f'{device_static_w:.3f}'])

        print_green(f'CSV summary saved to: {csv_file}')


# -------------------------
# Yosys Flow
# -------------------------
class YosysFlow(ImplementationFlow):
    def generate_project(self) -> None:
        print_blue(f"Running Yosys flow for board: '{self.technology}'")

        top_params = []
        for token in getattr(self, 'top_params', []):
            name, separator, value = token.partition('=')
            if (not separator or not value or
                    re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name) is None or
                    any(char in value for char in '\r\n\0')):
                raise ValueError(f'invalid top parameter: {token}')
            top_params.append((name, value))

        output_json: str = (
            f"build/{YOSYS_BOARDS[self.technology]['prefix']}.synth.json"
        )

        # An already-absolute d (e.g. RV-Bench's synth-fpga always resolves
        # against the materialised source root) must not be prefixed with
        # CURRENT_DIR too -- that produced a double-concatenated, unresolvable
        # path (CURRENT_DIR + '/' + an absolute path) for every caller that
        # passes absolute include dirs, silently breaking --include-dirs
        # whenever a core's top-level file `include`s a sibling header.
        include_args = [
            f'-I{d}' if os.path.isabs(d) else f'-I{CURRENT_DIR}/{d}'
            for d in self.include_dirs
        ]

        context: Dict[str, Any] = {
            'files': self.project_files,
            'top_module': self.top_module,
            'output_json': output_json,
            # Tcl lists preserve each path as one argument, including names
            # with spaces. The previous string joins split such paths before
            # Yosys or Surelog could open them.
            'tcl_files': [_tcl_word(path) for path in self.project_files],
            'tcl_include_args': [_tcl_word(arg) for arg in include_args],
            # Same shape as OpenRoadFlow's synth_slang_args (core/asic.py) --
            # extra flags for this flow's own SystemVerilog frontend
            # (synlig/Surelog's read_systemverilog, not SLANG -- different
            # tool, different flag surface, hence the separate name).
            'tcl_synlig_args': [
                _tcl_word(arg) for arg in getattr(self, 'synlig_args', [])
            ],
            'tcl_fpga_slang_args': [
                _tcl_word(arg) for arg in getattr(self, 'fpga_slang_args', [])
            ],
            'tcl_define_args': [
                _tcl_word(f'-D{item}') for item in getattr(self, 'defines', [])
            ],
            'slang_single_unit': not getattr(self, 'slang_multi_unit', False),
            'slang_top_interface_ports': getattr(self, 'slang_top_interface_ports', False),
            'classic_abc': False,
            # Slang otherwise elaborates every uninstantiated module as an
            # implicit top. Some vendor helper modules have invalid default
            # parameters and are not part of the selected design. Bind the
            # same named top and parameter values used by the synthesis step.
            'tcl_slang_top_args': [
                _tcl_word('--top'), _tcl_word(self.top_module),
                *[
                    word
                    for name, value in top_params
                    for word in (_tcl_word('-G'), _tcl_word(f'{name}={value}'))
                ],
            ],
            # Named core presets: NAME=VALUE tokens applied with `chparam`
            # after the read step (see templates/yosys.j2).
            'frontend': getattr(self, 'frontend', 'synlig'),
            'tcl_chparam_args': [
                word for name, value in top_params
                for word in (_tcl_word('-set'), _tcl_word(name), _tcl_word(value))
            ],
            # Keep both requested mapper modes for compatibility. The selected
            # engine is determined from Yosys's execution log, since some
            # builds enter ABC9 even when passed `-noabc9`.
            'synth_ecp5_flags': '-abc9' + (
                f" -latches {self.fpga_latches}"
                if getattr(self, 'fpga_latches', 'error') != 'error' else ''
            ),
        }

        write_template_to_file(
            self.env, 'yosys.j2', context, 'yosys_project.tcl'
        )
        # RV-Bench local addition (not upstream): a second project that reads
        # the same sources with Yosys's own Verilog frontend. run_tool() falls
        # back to it when the Surelog frontend aborts the process; see
        # templates/yosys_verilog.j2 for why that cannot be handled in TCL.
        write_template_to_file(
            self.env, 'yosys_verilog.j2', context, 'yosys_verilog.tcl'
        )
        # RV-Bench local addition (not upstream): a third project that reads
        # the same sources with Slang's full SystemVerilog frontend.  It is
        # only reached when both the Surelog and the plain `read_verilog`
        # projects fail; it covers cores whose SystemVerilog is too modern
        # for Yosys's parser but whose `read_systemverilog -link` crashes
        # (see templates/yosys_slang.j2).
        write_template_to_file(
            self.env, 'yosys_slang.j2', context, 'yosys_slang.tcl'
        )
        if getattr(self, 'classic_abc', False):
            write_template_to_file(
                self.env, 'yosys_slang.j2', dict(context, classic_abc=True),
                'yosys_slang_classic.tcl'
            )
        # RV-Bench local addition (not upstream): a fourth project that reads
        # the sources in Verilog-2005 mode (no `-sv`), for cores whose RTL
        # uses a SystemVerilog keyword as an identifier (`input int,`) and
        # therefore cannot go through any of the three SystemVerilog
        # frontends.  See templates/yosys_verilog2005.j2.
        write_template_to_file(
            self.env, 'yosys_verilog2005.j2', context, 'yosys_verilog2005.tcl'
        )

        # Keep the existing `-noabc9` retry scripts. The requested option does
        # not establish which mapper the installed Yosys actually executed.
        noabc9_context = dict(
            context, synth_ecp5_flags='-noabc9' + (
                f" -latches {self.fpga_latches}"
                if getattr(self, 'fpga_latches', 'error') != 'error' else ''
            ),
        )
        write_template_to_file(
            self.env, 'yosys.j2', noabc9_context, 'yosys_project_noabc9.tcl'
        )
        write_template_to_file(
            self.env, 'yosys_verilog.j2', noabc9_context,
            'yosys_verilog_noabc9.tcl',
        )
        write_template_to_file(
            self.env, 'yosys_slang.j2', noabc9_context,
            'yosys_slang_noabc9.tcl',
        )
        write_template_to_file(
            self.env, 'yosys_verilog2005.j2', noabc9_context,
            'yosys_verilog2005_noabc9.tcl',
        )
        os.makedirs('build', exist_ok=True)
        os.makedirs('reports', exist_ok=True)
        print_green(f"Yosys project files generated for '{self.technology}'")

    def run_tool(self) -> None:
        prefix: str = YOSYS_BOARDS[self.technology]['prefix']
        lpf_file: str = (
            f'{CONSTRAINTS_DIR}/{self.technology}.lpf'
            if self.constraint_file == 'default'
            else os.path.abspath(self.constraint_file)
        )

        yosys_path = TOOLCHAINS_INSTALL_PATH.get('yosys', '')

        frontend = getattr(self, 'frontend', 'synlig')
        if frontend == 'yosys':
            yosys_bin = os.getenv('YOSYS_EXE') or os.path.join(yosys_path, 'yosys')
        else:
            yosys_bin = os.getenv('SYNLIG_EXE') or os.path.join(yosys_path, 'synlig')
        nextpnr_bin = (os.getenv('NEXTPNR_ECP5_EXE') or
                       os.path.join(yosys_path, 'nextpnr-ecp5') or 'nextpnr-ecp5')
        ecppack_bin = (os.getenv('ECPPACK_EXE') or
                       os.path.join(yosys_path, 'ecppack') or 'ecppack')

        # RV-Bench local addition (not upstream): a previous run of this same
        # job shares the scratch directory and may have left a place-and-route
        # report behind.  nextpnr only overwrites it on success, so a run that
        # fails at placement would otherwise read the stale report and record
        # the previous run's numbers.  Drop it first so `report()` can tell
        # "nextpnr wrote nothing" from "nextpnr wrote this run's numbers".
        try:
            os.remove(f'reports/{prefix}_place_route.json')
        except OSError:
            pass
        mapped_path = f'build/{prefix}.synth.json'
        try:
            os.remove(mapped_path)
        except OSError:
            pass

        # Retry `-noabc9` only after a completed read. Record the mapper Yosys
        # actually entered rather than assuming that option selects classic ABC.
        slang_yosys = _slang_yosys_bin()
        synth_log = f'reports/{prefix}_synthesis.log'
        frontends: list[tuple[str, list[str]]] = [
            ('SystemVerilog', [yosys_bin, '-l', synth_log, '-c', 'yosys_project.tcl']),
            ('Yosys read_verilog', [yosys_bin, '-l', synth_log, '-c', 'yosys_verilog.tcl']),
        ]
        if slang_yosys:
            frontends.append(
                ('Slang', [slang_yosys, '-m', 'slang', '-l', synth_log, '-c', 'yosys_slang.tcl'])
            )
        frontends.append(
            ('Verilog-2005', [yosys_bin, '-l', synth_log, '-c', 'yosys_verilog2005.tcl'])
        )
        if getattr(self, 'classic_abc', False):
            if slang_yosys is None:
                raise ValueError('classic ABC requires the Slang Yosys executable')
            frontends = [('Slang', [slang_yosys, '-m', 'slang', '-l', synth_log,
                                    '-c', 'yosys_slang_classic.tcl'])]

        read_ok_marker = 'build/rvbench_read_ok'
        parser_marker = 'build/rvbench_effective_parser'
        synthesised = False
        last_error: subprocess.CalledProcessError | None = None
        attempts: list[dict[str, Any]] = []
        selected: dict[str, Any] | None = None
        flow_path = os.path.join(
            getattr(self, 'report_path', 'reports'), f'{prefix}_flow.json'
        )
        os.makedirs(os.path.dirname(flow_path), exist_ok=True)
        if os.path.exists(flow_path):
            os.remove(flow_path)

        def attempt(label: str, command: list[str], mapping: str) -> bool:
            nonlocal last_error, selected
            parser = ('read_verilog_sv' if frontend == 'yosys' else 'read_systemverilog') \
                if label == 'SystemVerilog' else {
                    'Yosys read_verilog': 'read_verilog_sv',
                    'Slang': 'read_slang',
                    'Verilog-2005': 'read_verilog_2005',
                }[label]
            entry: dict[str, Any] = {
                'parser': parser,
                'executable': os.path.realpath(shutil.which(command[0]) or command[0]),
                'mapping': mapping,
                'script': os.path.basename(command[-1]),
            }
            try:
                os.remove(synth_log)
            except OSError:
                pass
            try:
                os.remove(parser_marker)
            except OSError:
                pass

            def record_effective_parser() -> None:
                if os.path.isfile(parser_marker):
                    with open(parser_marker, encoding='utf-8') as marker:
                        actual = marker.read().strip()
                    if actual in {'read_systemverilog', 'read_verilog_sv'}:
                        entry['parser'] = actual

            def record_effective_mapping() -> None:
                observed = _observed_yosys_mapping(synth_log)
                if observed is not None:
                    entry['mapping_requested'] = mapping
                    entry['mapping'] = observed
                    entry['mapping_observed'] = True

            try:
                run_cmd(command)
            except subprocess.CalledProcessError as exc:
                last_error = exc
                record_effective_parser()
                record_effective_mapping()
                attempts.append({**entry, 'return_code': exc.returncode,
                                 'read_completed': os.path.exists(read_ok_marker)})
                return False
            record_effective_parser()
            record_effective_mapping()
            attempts.append({**entry, 'return_code': 0, 'read_completed': True})
            selected = entry
            return True

        for index, (label, command) in enumerate(frontends):
            if index:
                print_yellow(f'retrying with the {label} frontend')
            try:
                os.remove(read_ok_marker)
            except OSError:
                pass
            if attempt(label, command, 'abc' if getattr(self, 'classic_abc', False) else 'abc9'):
                synthesised = True
                break
            if getattr(self, 'classic_abc', False):
                break
            # The read succeeded (the marker exists) but synthesis failed:
            # retry with the requested `-noabc9` mode.
            noabc9 = [*command[:-1], command[-1].replace('.tcl', '_noabc9.tcl')]
            if not os.path.exists(read_ok_marker) or not os.path.exists(noabc9[-1]):
                continue
            print_yellow(
                f'{label} frontend read the design but the -abc9 synth step '
                f'failed; retrying with -noabc9'
            )
            os.remove(read_ok_marker)
            if attempt(label, noabc9, 'abc'):
                synthesised = True
                break
        flow_record = {
            'schema_version': 1,
            'requested_frontend': frontend,
            'selected': selected,
            'attempts': attempts,
        }
        temporary_path = flow_path + '.tmp'
        with open(temporary_path, 'w', encoding='utf-8') as output:
            json.dump(flow_record, output, indent=2)
            output.write('\n')
        os.replace(temporary_path, flow_path)
        if not synthesised and last_error is not None:
            raise last_error

        if os.path.isfile(mapped_path) and _mapped_top_cell_count(mapped_path, self.top_module) == 0:
            raise ValueError(f'empty_mapped_top: {self.top_module}')
        if os.path.isfile(synth_log) and not os.path.isfile(mapped_path):
            raise ValueError(f'missing_mapped_netlist: {self.top_module}')

        # RV-Bench local addition (not upstream): the metrics variant builds
        # the core's own top, which is not a board-level design and has no
        # board pin constraints.  A core with more than 381 user ports (the
        # ECP5 45K's IO budget) therefore cannot be placed: nextpnr tries to
        # insert an IO buffer for every port and runs out of TRELLIS_IO BELs.
        # nextpnr's `--out-of-context` mode skips IO buffer insertion and
        # global promotion entirely, which is exactly what a utilisation and
        # timing estimate needs; the board variant still places IO.
        # In that mode nextpnr cannot emit a Trellis textcfg. The default
        # writes a post-PnR JSON, but metrics can omit that optional export
        # when the separate placement report is the required output.
        nextpnr_input = mapped_path
        if getattr(self, 'normalize_record_ports', False):
            nextpnr_input = _record_port_netlist(
                mapped_path, self.top_module, lpf_file,
                f'build/{prefix}.nextpnr.json',
                f'build/{prefix}.pnr_port_map.json')
        nextpnr_args = [
            nextpnr_bin,
            '--json',
            nextpnr_input,
            '--lpf',
            lpf_file,
            YOSYS_BOARDS[self.technology]['option'],
            '--package',
            YOSYS_BOARDS[self.technology]['package'],
            '--speed',
            YOSYS_BOARDS[self.technology]['speed'],
            '--lpf-allow-unconstrained',
            '--report',
            f'reports/{prefix}_place_route.json',
            *getattr(self, 'nextpnr_args', []),
        ]
        if not self.bitstream:
            nextpnr_args += [
                '--out-of-context',
                '--ignore-loops',
                '--timing-allow-fail',
            ]
            if getattr(self, 'write_pnr_json', True):
                nextpnr_args += ['--write', f'build/{prefix}.pnr.json']
        else:
            nextpnr_args += ['--textcfg', f'build/{prefix}.config']

        # RV-Bench local addition (not upstream): for a metrics-only run a
        # design that does not fit or misses timing is a *result*, not a
        # failure -- "the core would need 131% of the LUTs" is exactly the
        # number the metrics variant is meant to report.  nextpnr exits
        # non-zero and writes no report in that case, so let the run
        # continue and fall back to the synthesis utilisation in report().
        if not self.bitstream:
            try:
                placement_limit = getattr(self, 'nextpnr_timeout', None)
                if placement_limit is None:
                    run_cmd(nextpnr_args)
                else:
                    run_cmd(nextpnr_args, timeout_seconds=placement_limit)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                print_yellow(
                    'nextpnr did not complete (placement failure or time limit); '
                    'reporting synthesis utilisation without timing'
                )
        else:
            run_cmd(nextpnr_args)

        # RV-Bench local patch: metrics-only runs skip the bitstream pack.
        # The nextpnr report already carries utilisation and timing, so the
        # .bit is dead weight for a metrics variant.
        if self.bitstream:
            run_cmd(
                [
                    ecppack_bin,
                    '--compress',
                    '--input',
                    f'build/{prefix}.config',
                    '--bit',
                    f'{prefix}.bit',
                ]
            )

    def clean(self) -> None:
        run_cmd(['rm', '-rf', 'build', '*.bit', '*.json', '*.rpt', 'slpp_all'], check=False)

    def _find_synth_log(self) -> str | None:
        """Use this flow's Yosys log, with older standalone paths as fallback."""
        for candidate in (
            f'reports/{YOSYS_BOARDS[self.technology]["prefix"]}_synthesis.log',
            'subprocess.stdout.log', 'stdout.log',
        ):
            if os.path.isfile(candidate):
                return candidate
        return None

    def report(self, report_path: str = 'reports') -> None:

        print_blue(f"Generating report for board: '{self.technology}'")
        
        prefix: str = YOSYS_BOARDS[self.technology]['prefix']
        json_report_path: str = f'reports/{prefix}_place_route.json'
        csv_path: str = f'{report_path}/{prefix}_report.csv'

        # --- Lê o JSON ---
        # RV-Bench local addition (not upstream): when the metrics-only
        # run did not fit (or missed timing), nextpnr writes no report, so
        # fall back to the `synth_ecp5` utilisation from the job log.  That
        # still answers "how much of the board would it occupy"; the timing
        # side is unavailable, so only the utilisation is reported.
        if os.path.exists(json_report_path):
            with open(json_report_path, 'r') as f:
                data: Dict[str, Any] = json.load(f)
            fmax_info: Dict[str, Any] = data.get('fmax', {})
            util_info: Dict[str, Any] = data.get('utilization', {})
        else:
            print_yellow(
                'nextpnr report missing; falling back to synth_ecp5 '
                'utilisation (timing unavailable)'
            )
            fmax_info = {}
            log_path = self._find_synth_log()
            util_info = (
                _parse_synth_ecp5_utilization(log_path, self.technology)
                if log_path
                else {}
            )
            if log_path:
                os.makedirs(report_path, exist_ok=True)
                destination = os.path.join(report_path, f'{prefix}_synthesis.log')
                if os.path.realpath(log_path) != os.path.realpath(destination):
                    shutil.copy2(log_path, destination)

        os.makedirs(report_path, exist_ok=True)

        with open(csv_path, 'w', newline='') as csvfile:
            writer = csv.writer(csvfile)

            writer.writerow(['Resource', 'Used', 'Available', 'Utilization %'])

            # --- FMAX ---
            # The legacy CSV has only one FMAX key. A multi-clock job keeps
            # each clock in the authoritative nextpnr JSON instead of writing
            # duplicate CSV resource keys that cannot be normalized safely.
            for clk, values in fmax_info.items() if len(fmax_info) == 1 else ():
                achieved: float = values.get('achieved', 0.0)
                constraint: float = values.get('constraint', 0.0)
                if achieved <= 0:
                    continue
                writer.writerow(
                    [
                        'FMAX',
                        f'{constraint:.2f}',
                        f'{achieved:.2f}',
                        f'{constraint / achieved * 100:.2f}%',
                    ]
                )

            # --- UTILIZATION ---

            for res, values in util_info.items():
                used: int = values.get('used', 0)
                available: int = values.get('available', 0)
                percent: int = (
                    int(round((used / available) * 100))
                    if available > 0
                    else 0
                )
                writer.writerow([res, used, available, f'{percent}%'])

        print_green(f'Report CSV generated at: {csv_path}')

        print_blue('=' * 60)
        print_blue(f' FPGA Flow Summary for board: {self.technology}')
        print_blue('=' * 60)

        # --- FMAX ---
        print_green('Clock Frequency (Fmax):')
        for clk, values in fmax_info.items():
            achieved: float = values.get('achieved', 0.0)
            constraint: float = values.get('constraint', 0.0)
            status: str = 'OK' if achieved >= constraint else 'VIOLATED'
            print(
                f'  {clk:<35} {achieved:8.2f} MHz '
                f'(constraint {constraint:.2f} MHz) -> {status}'
            )
        print('')

        # --- UTILIZATION ---
        print_green('Resource Utilization:')
        header = f"{'Resource':<20} {'Used':>8} {'Avail':>8} {'Util %':>8}"
        print(header)
        print('-' * len(header))

        for res, values in util_info.items():
            used: int = values.get('used', 0)
            available: int = values.get('available', 0)
            percent: int = (
                int(round((used / available) * 100)) if available > 0 else 0
            )
            print(f'{res:<20} {used:8} {available:8} {percent:7}%')

        print_blue('=' * 60)
        print_green('Flow summary generated successfully ')


# -------------------------
# Gowin Flow
# -------------------------
class GowinFlow(ImplementationFlow):
    def generate_project(self) -> None:
        print_blue(f"Running Gowin flow for board: '{self.technology}'")

        constraints: List[str] = [
            f'{CONSTRAINTS_DIR}/{self.technology}.sdc'
            if self.constraint_file == 'default'
            else os.path.abspath(self.constraint_file),
            f'{CONSTRAINTS_DIR}/{self.technology}.cst'
            if self.constraint_file == 'default'
            else os.path.abspath(self.constraint_file),
        ]

        context: Dict[str, Any] = {
            'files': self.project_files,
            'constraints': constraints,
            'top_module': self.top_module,
            'device_name': GOWIN_BOARDS[self.technology]['device_name'],
            'device_package': GOWIN_BOARDS[self.technology]['device_package'],
            'prefix': GOWIN_BOARDS[self.technology]['prefix'],
            'options': {},
        }

        write_template_to_file(
            self.env, 'gowin.j2', context, 'gowin_project.tcl'
        )
        print_green(f"Gowin project files generated for '{self.technology}'")

    def run_tool(self) -> None:
        gowin_path = TOOLCHAINS_INSTALL_PATH.get('gowin', '')
        gowin_bin = os.path.join(gowin_path, 'gw_sh') or 'gw_sh'

        run_cmd([gowin_bin, 'gowin_project.tcl'])

    def clean(self) -> None:
        run_cmd(['rm', '-rf', 'build', 'reports', '*.jou', '*.log', '*.bit'], check=False)

    def report(self, report_path: str = 'reports') -> None:
        pass


# -------------------------
# Factory
# -------------------------
def get_flow(
    board_name: str,
    project_files: List[str],
    constraint_file: str,
    top_module: str,
    include_dirs: List[str],
    env: Environment,
) -> ImplementationFlow:
    if board_name in VIVADO_BOARDS:
        return VivadoFlow(
            technology=board_name, project_files=project_files, constraint_file=constraint_file, top_module=top_module, env=env, include_dirs=include_dirs
        )
    elif board_name in YOSYS_BOARDS:
        return YosysFlow(
            technology=board_name, project_files=project_files, constraint_file=constraint_file, top_module=top_module, env=env, include_dirs=include_dirs
        )
    elif board_name in GOWIN_BOARDS:
        return GowinFlow(
            technology=board_name, project_files=project_files, constraint_file=constraint_file, top_module=top_module, env=env, include_dirs=include_dirs
        )
    else:
        raise ValueError(f"Board '{board_name}' not supported.")


# -------------------------
# Função principal
# -------------------------
def run_fpga_flow(
    board_name: str,
    project_files: List[str],
    include_dirs: List[str],
    constraint_file: str = 'default',
    top_module: str = 'processorci_top',
    get_reports: bool = False,
    clean: bool = False,
    report_path: str = 'reports',
    synlig_args: list[str] | None = None,
    fpga_slang_args: list[str] | None = None,
    fpga_latches: str = 'error',
    nextpnr_args: list[str] | None = None,
    frontend: str = 'synlig',
    slang_multi_unit: bool = False,
    slang_top_interface_ports: bool = False,
    classic_abc: bool = False,
    top_params: list[str] | None = None,
    defines: list[str] | None = None,
    bitstream: bool = True,
    vivado_systemverilog: bool = False,
    vivado_vhdl_libraries: dict[str, str] | None = None,
    vivado_vhdl_standard: str = '08',
    vivado_shared_verilog_unit: bool = False,
    nextpnr_timeout: int | None = None,
    write_pnr_json: bool = True,
    normalize_record_ports: bool = False,
) -> None:
    board_name = board_name.lower()

    if board_name not in SUPPORTED_BOARDS:
        raise ValueError(f"Board '{board_name}' is not supported.")

    if vivado_vhdl_libraries is not None:
        if board_name not in VIVADO_BOARDS or not isinstance(vivado_vhdl_libraries, dict):
            raise ValueError('Vivado VHDL library map requires a Vivado target and JSON object')
        selected = {os.path.abspath(path) for path in project_files
                    if os.path.splitext(path)[1].lower() in {'.vhd', '.vhdl'}}
        if (set(vivado_vhdl_libraries) != selected
                or any(not isinstance(name, str) or
                       re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', name) is None
                       for name in vivado_vhdl_libraries.values())):
            raise ValueError('Vivado VHDL library map must cover exactly the selected VHDL files')
    if vivado_vhdl_standard not in {'93', '08'} or (vivado_vhdl_standard != '08'
                                                     and board_name not in VIVADO_BOARDS):
        raise ValueError('unsupported Vivado VHDL standard')
    if vivado_shared_verilog_unit and (board_name not in VIVADO_BOARDS
            or not all(os.path.splitext(path)[1].lower() in {'.v', '.sv', '.vh', '.h'}
                       for path in project_files)
            or not any(os.path.splitext(path)[1].lower() in {'.vh', '.h'}
                       for path in project_files)):
        raise ValueError('shared Vivado Verilog unit requires selected Verilog and a header')
    if classic_abc and (board_name not in YOSYS_BOARDS or frontend != 'yosys'):
        raise ValueError('classic ABC requires a Yosys ECP5 flow')
    if classic_abc and fpga_latches != 'error':
        raise ValueError('classic ABC requires the default FPGA latch policy')
    if classic_abc and bitstream:
        raise ValueError('classic ABC is limited to metrics-only FPGA jobs')

    write_defines(board_name)

    env: Environment = Environment(
        loader=FileSystemLoader(TEMPLATES_DIR),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )

    flow: ImplementationFlow = get_flow(
        board_name=board_name,
        project_files=project_files,
        constraint_file=constraint_file,
        top_module=top_module,
        include_dirs=include_dirs,
        env=env,
    )
    flow.synlig_args = synlig_args or []
    flow.fpga_slang_args = fpga_slang_args or []
    if fpga_latches not in {'error', 'warn', 'info'}:
        raise ValueError(f'unsupported FPGA latch policy: {fpga_latches}')
    flow.fpga_latches = fpga_latches
    flow.nextpnr_args = nextpnr_args or []
    flow.nextpnr_timeout = nextpnr_timeout
    flow.write_pnr_json = write_pnr_json
    flow.normalize_record_ports = normalize_record_ports
    flow.frontend = frontend
    flow.slang_multi_unit = slang_multi_unit
    flow.slang_top_interface_ports = slang_top_interface_ports
    flow.classic_abc = classic_abc
    flow.report_path = report_path
    flow.top_params = top_params or []
    flow.defines = defines or []
    # RV-Bench local patch: metrics-only runs skip the bitstream step.
    flow.bitstream = bitstream
    flow.vivado_systemverilog = vivado_systemverilog
    flow.vivado_vhdl_libraries = vivado_vhdl_libraries
    flow.vivado_vhdl_standard = vivado_vhdl_standard
    flow.vivado_shared_verilog_unit = vivado_shared_verilog_unit
    flow.run()

    if get_reports:
        flow.report(report_path=report_path)

    if clean:
        flow.clean()
