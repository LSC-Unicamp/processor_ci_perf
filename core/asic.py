# core/asic.py
import os
import re
import json
import hashlib
import subprocess
from pathlib import Path
from core import ensure_env
from typing import Any, Dict

from jinja2 import Environment, FileSystemLoader

from core import (
    CONSTRAINTS_DIR,
    TEMPLATES_DIR,
    ImplementationFlow,
    run_cmd,
    write_template_to_file,
)
from core.log import print_blue, print_green, print_red, print_yellow
from core.pdk_defines import DEFINES_BY_PDK, SUPPORTED_PDKS
from core.backends.asic.live_gate import run_live_design_gate, LiveDesignGateError
from scripts.asic_synthesis_stages import capture_synthesis_stages

TOOLCHAINS_INSTALL_PATH = {
    'openroad': os.getenv(
        'OPENROAD_INSTALL_PATH', '/eda/asic/OpenROAD-flow-scripts/'
    ),
}


# -------------------------
# OpenRoad Flow
# -------------------------
class OpenRoadFlow(ImplementationFlow):
    def generate_project(self) -> None:
        print_blue(f"Running OpenRoad flow for PDK: '{self.technology}'")

        constraints: str = (
            f'{CONSTRAINTS_DIR}/openroad.sdc'
            if self.constraint_file == 'default'
            else self.constraint_file
        )

        context: Dict[str, Any] = {
            'design_name': self.top_module,
            'verilog_files': self.project_files,
            'verilog_files_file': getattr(self, 'filelist', None),
            'synth_slang_args': ' '.join(getattr(self, 'slang_args', [])),
            'slang_diag_json': os.environ.get('RVB_SLANG_DIAG_JSON', ''),
            'verilog_top_params': [
                token.split('=', 1) for token in getattr(self, 'top_params', [])
            ],
            'sdc_file': constraints,
            'design_nickname': self.top_module,
            'platform': self.technology,
            # IHP's PDN ring extends well beyond the default 2 um margin.
            # Keep the other platforms' established floorplan dimensions.
            'core_margin': 20 if self.technology == 'ihp-sg13g2' else 2,
            'core_utilization': 5,
            'place_density': 0.10,
            'synth_hdl_frontend': 'slang',
            'synth_hierarchical': True,
            'synth_min_keep_size': 10,
            'additional_lefs': DEFINES_BY_PDK[self.technology].get('additional_lefs', False),
            'additional_lef_files': DEFINES_BY_PDK[self.technology].get(
                'additional_lef_files', []
            ),
            'additional_libs': DEFINES_BY_PDK[self.technology].get('additional_libs', False),
            'additional_lib_files': DEFINES_BY_PDK[self.technology].get(
                'additional_lib_files', []
            ),
            'include_dirs': self.include_dirs,
            'synth_slang_args': ' '.join(getattr(self, 'slang_args', [])),
            # ORFS stops synthesis when an inferred read/write memory exceeds
            # SYNTH_MEMORY_MAX_BITS (default 4096) and no PDK macro covers it.
            # The wrapper sets both from the core config (see
            # synth_asic.py's `_environment`); an empty value leaves ORFS's
            # own default in place.
            'synth_memory_max_bits': os.environ.get('SYNTH_MEMORY_MAX_BITS', ''),
            'synth_mock_large_memories': os.environ.get(
                'SYNTH_MOCK_LARGE_MEMORIES', ''
            ),
            'pdn_tcl': os.environ.get('RVB_PDN_TCL', ''),
            'routing_layer_adjustment': os.environ.get('RVB_ROUTING_LAYER_ADJUSTMENT', ''),
            'detailed_route_end_iteration': os.environ.get('RVB_DETAILED_ROUTE_END_ITERATION', ''),
            'mem_macro_lefs': [],
            'mem_macro_libs': [],
        }

        if os.environ.get('RVB_MEM_MACROS') == '1':
            for pair in os.environ.get('RVB_MEM_MACRO_VIEWS', '').split():
                lef, separator, lib = pair.partition(';')
                if not separator or not os.path.isfile(lef) or not os.path.isfile(lib):
                    raise FileNotFoundError(f'incomplete FakeRAM view pair: {pair}')
                context['mem_macro_lefs'].append(lef)
                context['mem_macro_libs'].append(lib)

        write_template_to_file(self.env, 'openroad.j2', context, 'openroad.mk')
        print_green(
            f"OpenRoad project files generated for '{self.technology}' PDK."
        )

    def run_tool(self) -> None:
        ensure_env("CLK_PORT", "clk")
        
        openroad_path = TOOLCHAINS_INSTALL_PATH.get('openroad', '')
        if not openroad_path or not os.path.exists(openroad_path):
            raise EnvironmentError(
                'OpenRoad toolchain path is not set or does not exist.'
            )

        openroad_makefile_path = os.path.join(openroad_path, 'flow/Makefile')

        # RV-Bench local addition (not upstream): the OpenROAD binaries shipped
        # in the OpenROAD-flow-scripts build image carry a RUNPATH pointing at
        # /opt/or-tools/lib, which is not writable on this host.  The
        # libraries are extracted next to the binary instead; point
        # LD_LIBRARY_PATH at them so both `openroad` and `sta` load.
        extra_libs = os.environ.get('ORFS_LIBRARY_PATH', '')
        if extra_libs:
            os.environ['LD_LIBRARY_PATH'] = (
                extra_libs + ':'
                + os.environ.get('LD_LIBRARY_PATH', '')
            ).strip(':')
        # The Tcl runtime shipped in the OpenROAD build image is not in the
        # host's default Tcl search path; point TCL_LIBRARY at its init.tcl.
        tcl_library = os.environ.get('ORFS_TCL_LIBRARY', '')
        if tcl_library:
            os.environ['TCL_LIBRARY'] = tcl_library

        base = ['make', f'--file={openroad_makefile_path}',
                'DESIGN_CONFIG=openroad.mk']
        canonical_rel = (f'results/{self.technology}/{self.top_module}/base/'
                         '1_1_yosys_canonicalize.rtlil')
        exit_code = None
        try:
            run_cmd([*base, 'check-yosys', 'check-openroad', canonical_rel])
            gate = run_live_design_gate(
                top=self.top_module, canonical_rtlil=Path(canonical_rel),
                output_dir=Path.cwd(),
                yosys_executable=(os.environ.get('YOSYS_EXE')
                                  or '/rv-bench/toolchain/oss-cad-suite/bin/yosys'),
            )
            if (hashlib.sha256(Path(canonical_rel).read_bytes()).hexdigest()
                    != gate['rtlil_sha256']):
                raise LiveDesignGateError('canonical_changed_after_gate', gate)
            # Keep the release's macro views and physical-flow settings in
            # openroad.mk while making the pre-mapping gate explicit.
            run_cmd([*base, 'synth', 'floorplan', 'place', 'cts', 'route',
                     'do-finish'])
            exit_code = 0
        except subprocess.CalledProcessError as exc:
            exit_code = exc.returncode
            raise
        except LiveDesignGateError:
            exit_code = 2
            raise
        finally:
            stages = capture_synthesis_stages(
                Path.cwd(), self.technology, self.top_module, exit_code)
            Path('synthesis_stages.json').write_text(
                json.dumps(stages, sort_keys=True, indent=2) + '\n')

    def clean(self) -> None:
        run_cmd(['rm', '-rf', 'build', 'reports', '*.jou', '*.log', '*.bit'], check=False)


    def report(self, report_path: str = 'reports') -> None:
        print_blue(f"Generating report for PDK: '{self.technology}'")

        os.makedirs(report_path, exist_ok=True)

        csv_path = os.path.join(report_path, f'{self.technology}_report.csv')
        synth_stats_path: str = f'reports/{self.technology}/{self.top_module}/base/synth_stat.txt'
        finish_timing: str = f'reports/{self.technology}/{self.top_module}/base/6_finish.rpt'

        clock_info: Dict[str, float] = {}
        if os.path.exists(finish_timing):
            with open(finish_timing, 'r') as f:
                content = f.read()

                # Regex para pegar period_min e fmax
                clock_matches = re.findall(
                    r'^\s*(\S+)\s+period_min\s*=\s*([0-9]*\.?[0-9]+)\s+fmax\s*=\s*([0-9]*\.?[0-9]+)',
                    content,
                    re.MULTILINE
                )

                for clk_name, period_str, fmax_str in clock_matches:
                    try:
                        period_min = float(period_str)
                        fmax = float(fmax_str)
                        clock_info[clk_name] = {'period_min': period_min, 'fmax': fmax}
                    except ValueError:
                        continue

        # --- PARSE SYNTHESIS STATISTICS ---
        cell_usage: Dict[str, Dict[str, float]] = {}
        chip_area = 0.0
        seq_area = 0.0

        if os.path.exists(synth_stats_path):
            with open(synth_stats_path, 'r') as f:
                lines = f.readlines()
                for line in lines:
                    # Captura linhas de células: quantidade, área, nome
                    cell_match = re.match(r'^\s*(\d+)\s+([0-9]*\.?[0-9]+)\s+(\S+)', line)
                    if cell_match:
                        count = int(cell_match.group(1))
                        area = float(cell_match.group(2))
                        cell_name = cell_match.group(3)
                        cell_usage[cell_name] = {'count': count, 'area': area}

                    # Captura Chip area
                    chip_match = re.match(r'^\s*Chip area for module.*:\s*([0-9]*\.?[0-9]+)', line)
                    if chip_match:
                        chip_area = float(chip_match.group(1))

                    # Captura sequential elements area
                    seq_match = re.match(r'^\s*of which used for sequential elements:\s*([0-9]*\.?[0-9]+)', line)
                    if seq_match:
                        seq_area = float(seq_match.group(1))

        # Hierarchical Yosys statistics contain one "Chip area for module"
        # line per module; the last one is often a leaf, not the chip. ORFS
        # writes its placed total, including macros, to the final metrics JSON.
        final_metrics_path = (
            f'logs/{self.technology}/{self.top_module}/base/6_report.json')
        if os.path.exists(final_metrics_path):
            with open(final_metrics_path, 'r') as f:
                final_metrics = json.load(f)
            placed_area = final_metrics.get('finish__design__instance__area')
            if isinstance(placed_area, (int, float)) and placed_area > 0:
                chip_area = float(placed_area)

        # --- PRINT RESULTS ---
        print_green("\nClock Information:")
        for clk, info in clock_info.items():
            print(f"{clk}: period_min = {info['period_min']} ns, fmax = {info['fmax']} MHz")

        print_green("\nCell Usage:")
        for cell, stats in cell_usage.items():
            print(f"{cell:<20} count={stats['count']:<5} area={stats['area']}")

        print_green(f"\nChip Area: {chip_area} (sequential: {seq_area})")

        # --- WRITE CSV ---
        import csv
        with open(csv_path, 'w', newline='') as csvf:
            writer = csv.writer(csvf)
            writer.writerow(['Type', 'Name', 'Count', 'Area'])
            for cell, stats in cell_usage.items():
                writer.writerow(['Cell', cell, stats['count'], stats['area']])
            writer.writerow(['Chip', 'Total', '', chip_area])
            writer.writerow(['Chip', 'Sequential', '', seq_area])
            for clk, info in clock_info.items():
                writer.writerow(['Clock', clk, info['period_min'], info['fmax']])
        
        print_green(f"\nCSV summary saved to: {csv_path}")



def run_asic_flow(
    pdk_name: str,
    project_files: list[str],
    include_dirs: list[str],
    constraint_file: str = 'default',
    top_module: str = 'processorci_top',
    get_reports: bool = False,
    clean: bool = False,
    report_path: str = 'reports',
    slang_args: list[str] | None = None,
    filelist: str | None = None,
    top_params: list[str] | None = None,
) -> None:
    pdk_name = pdk_name.lower()
    if pdk_name not in SUPPORTED_PDKS:
        raise ValueError(
            f"PDK '{pdk_name}' is not supported. Supported PDKs: {SUPPORTED_PDKS}"
        )

    env: Environment = Environment(
        loader=FileSystemLoader(TEMPLATES_DIR),
        trim_blocks=True,
        lstrip_blocks=True,
    )

    flow = OpenRoadFlow(
        technology=pdk_name,
        project_files=project_files,
        constraint_file=constraint_file,
        top_module=top_module,
        env=env,
        include_dirs=include_dirs,
    )
    flow.slang_args = slang_args or []
    flow.filelist = filelist
    flow.top_params = top_params or []

    flow.run()

    if get_reports:
        flow.report(report_path=report_path)

    if clean:
        flow.clean()
