# main.py
import argparse
import json
import os
import re
import shlex
import sys

from core.asic import run_asic_flow
from core.fpga import run_fpga_flow
from core.log import print_blue, print_green, print_red, print_yellow
from core.processor_ci_internals import CONTROLLER_FILES, PROCESSOR_INTERNAL_FILES

INSTALL_DIR: str = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROJECT_PATH = '/eda/processor_ci_perf'
DEFAULT_CONFIG_PATH = '/eda/processor_ci/config'
PROCESSOR_CI_PATH = os.getenv('PROCESSOR_CI_PATH', '/eda/processor_ci')

RVB_CORE_NAME = os.environ.get('RVB_CORE_NAME', None)
RVB_CORE_FOLDER = os.environ.get('RVB_CORE_FOLDER', None)
RVB_CORE_REPO = os.environ.get('RVB_CORE_REPO', None)
RVB_CORE_CONFIG = os.environ.get('RVB_CORE_CONFIG', None)
RVB_BENCH_ROOT = os.environ.get('RVB_BENCH_ROOT', None)
RVB_FLOW = os.environ.get('RVB_FLOW', None)
RVB_TECHNOLOGY = os.environ.get('RVB_TECHNOLOGY', None)



def main() -> None:
    running_from_rvbench = RVB_CORE_NAME is not None

    parser = argparse.ArgumentParser(description='Run FPGA or ASIC flow')
    parser.add_argument(
        '-F',
        '--flow',
        choices=['fpga', 'asic'],
        required=not running_from_rvbench,
        default=os.getenv("RVB_FLOW"),
        help='Flow type to run',
    )
    parser.add_argument(
        '-T', '--top', default='processorci_top', help='Top module name'
    )
    parser.add_argument(
        '-t',
        '--technology',
        required=not running_from_rvbench,
        default=os.getenv("RVB_TECHNOLOGY"),
        help='Technology/PDK name for ASIC flow or FPGA platform',
    )
    parser.add_argument(
        '-f', '--files', nargs='+', default=[], help='List of project files'
    )
    parser.add_argument('--filelist', help='ASIC SLANG file list, one source per line')
    parser.add_argument('--nextpnr-args', default='', help='FPGA nextpnr arguments')
    parser.add_argument('--nextpnr-timeout', type=int, default=None,
                        help='Bound nextpnr placement in seconds for metrics runs')
    parser.add_argument('--omit-pnr-json', action='store_true',
                        help='Omit optional post-placement JSON while keeping the placement report')
    parser.add_argument('--normalize-record-ports', action='store_true',
                        help='Escape VHDL record-field port labels in a copied nextpnr input')
    parser.add_argument('--fpga-frontend', choices=['synlig', 'yosys'],
                        default='synlig', help='FPGA RTL frontend')
    parser.add_argument('--fpga-slang-multi-unit', action='store_true',
                        help='Parse each FPGA SLANG fallback source in its own compilation unit')
    parser.add_argument('--fpga-slang-top-interface-ports', action='store_true',
                        help='Allow interface ports on the declared FPGA SLANG fallback top')
    parser.add_argument('--fpga-classic-abc', action='store_true',
                        help='Use an explicit Yosys ECP5 stage split with classic ABC mapping')
    parser.add_argument('--vivado-systemverilog', action='store_true',
                        help='Read .v sources as SystemVerilog in Vivado')
    parser.add_argument('--vivado-vhdl-library-map',
                        help='JSON object mapping selected absolute VHDL paths to authored Vivado libraries')
    parser.add_argument('--vivado-vhdl-standard', choices=['93', '08'], default='08',
                        help='VHDL standard for Vivado source reads (default: 08)')
    parser.add_argument('--vivado-shared-verilog-unit', action='store_true',
                        help='Read the selected Verilog files in one ordered Vivado compilation unit')
    parser.add_argument('--top-params', nargs='+', default=[],
                        help='Top-module overrides as NAME=VALUE tokens')
    parser.add_argument('--defines', nargs='+', default=[],
                        help='Verilog preprocessor macros as NAME or NAME=VALUE tokens')
    parser.add_argument(
        '--no-bitstream',
        action='store_true',
        help=(
            'Skip the bitstream step. RV-Bench local patch: the metrics '
            'variant builds the core\'s own top, which has no board pin '
            'constraints, so write_bitstream would fail DRC (NSTD-1/UCIO-1) '
            'for wide cores. Utilisation and timing reports are still '
            'written.'
        ),
    )
    parser.add_argument(
        '-p',
        '--constraint',
        default='default',
        help='Constraint file name (default uses built-in constraints)',
    )
    parser.add_argument(
        '-c',
        '--config',
        default=DEFAULT_CONFIG_PATH,
        help='Path to the config directory',
    )
    parser.add_argument(
        '-u',
        '--use-config',
        action='store_true',
        help='Use default config files from config directory or use provided files',
    )
    parser.add_argument(
        '-r',
        '--reports',
        action='store_true',
        help='Generate reports after flow completion',
    )
    parser.add_argument(
        '-C',
        '--clean',
        action='store_true',
        help='Clean intermediate files after flow completion',
    )
    parser.add_argument(
        '-R', '--report-path', default='reports', help='Path to save reports'
    )
    parser.add_argument(
        '-P',
        '--processor-ci-path',
        default=PROCESSOR_CI_PATH,
        help='Path to the Processor CI directory',
    )
    parser.add_argument(
        '-U',
        '--use-pci-wrapper',
        action='store_true',
        help='Use Processor CI wrapper RTL files with available for this flow',
    )
    parser.add_argument(
        '-I',  # identifier of core
        '--core-id',
        type=str,
        required=False,
        help='Identifier of the core to use configuration from config directory',
    )
    parser.add_argument(
        '-i',  # include dirs
        '--include-dirs',
        nargs='+',
        default=[],
        help='List of directories to include in the flow',
    )
    parser.add_argument(
        '--slang-args',
        type=str,
        default='',
        help=(
            'Extra flags passed to the ASIC flow\'s SLANG frontend '
            '(ORFS SYNTH_SLANG_ARGS), as one space-separated string, e.g. '
            '"--ignore-initial --ignore-timing". A single string, not '
            'nargs="+", because the values themselves start with "--" and '
            'argparse would otherwise try to parse them as new options.'
        ),
    )
    parser.add_argument(
        '--synlig-args',
        type=str,
        default='',
        help=(
            'Extra flags passed to the FPGA (Yosys) flow\'s synlig/Surelog '
            'frontend (read_systemverilog), as one space-separated string, '
            'e.g. "-noassert". Same shape as --slang-args, for the same '
            'reason -- a different tool with a different flag surface, so a '
            'separate flag rather than reusing --slang-args.'
        ),
    )
    parser.add_argument(
        '--fpga-slang-args',
        type=str,
        default='',
        help='Extra read_slang flags for the FPGA fallback, as one space-separated string.',
    )
    parser.add_argument(
        '--fpga-latches',
        choices=('error', 'warn', 'info'),
        default='error',
        help='ECP5 handling for latches mapped into LUTs; default rejects them.',
    )

    args = parser.parse_args()
    if args.filelist and (args.files or args.use_config):
        parser.error('--filelist cannot be combined with --files or --use-config')
    if args.filelist and not os.path.isfile(args.filelist):
        parser.error(f'file list not found: {args.filelist}')
    if any(not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*=\S+', item)
           for item in args.top_params):
        parser.error('--top-params requires NAME=VALUE tokens')
    if any(not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*(?:=[A-Za-z0-9_.+\-]+)?', item)
           for item in args.defines):
        parser.error('--defines requires NAME or NAME=VALUE tokens')
    names = [item.partition('=')[0] for item in args.defines]
    if len(names) != len(set(names)):
        parser.error('--defines contains duplicate macro names')
    
    if not args.flow:
        print_red("Error: flow not provided (use -F or RVB_FLOW).")
        sys.exit(1)

    if not args.technology:
        print_red('Error: Technology/PDK name is required.')
        print_red("Error: technology not provided (use -t or RVB_TECHNOLOGY).")
        sys.exit(1)

    if args.files and args.use_config:
        print_yellow(
            'Warning: Both project files and use-config flag are provided. Ignoring provided files and using config files.'
        )

    files = args.files if args.files else []
    top_module = args.top if args.top else 'processorci_top'
    include_dirs = args.include_dirs if args.include_dirs else []

    config_data = {}

    # Caso esteja rodando pelo RVBench
    if running_from_rvbench:
        if not RVB_CORE_CONFIG:
            print_red("Error: RVB_CORE_CONFIG not defined.")
            sys.exit(1)

        print_blue(f"[RVBench] Using core config: {RVB_CORE_CONFIG}")

        with open(RVB_CORE_CONFIG, "r", encoding="utf-8") as file:
            config_data = json.load(file)

        files = config_data.get("files", [])
        include_dirs = config_data.get("include_dirs", [])
        top_module = config_data.get("top_module", top_module)

    # modo manual antigo
    elif args.use_config:
        with open(args.config, "r", encoding="utf-8") as file:
            config_data = json.load(file)

        files = config_data.get("files", [])
        include_dirs = config_data.get("include_dirs", [])
        top_module = config_data.get("top_module", top_module)

    if args.use_pci_wrapper:
        top_module = 'fpga_top'

        controller_path = args.processor_ci_path.replace(
            'processor_ci', 'processor-ci-controller/'
        )

        for i in CONTROLLER_FILES:
            files.append(os.path.join(controller_path, i))

        for i in PROCESSOR_INTERNAL_FILES:
            files.append(os.path.join(args.processor_ci_path, i))

        if not args.core_id:
            print_red(
                'Error: Core ID is required when using Processor CI wrapper.'
            )
            sys.exit(1)

        files.append(
            os.path.join(args.processor_ci_path, f'rtl/{args.core_id}.sv')
        )

    if args.flow == 'fpga':
        if args.filelist:
            parser.error('--filelist is only supported by the ASIC flow')
        if args.nextpnr_timeout is not None and args.nextpnr_timeout <= 0:
            parser.error('--nextpnr-timeout must be a positive number of seconds')
        if args.omit_pnr_json and not args.no_bitstream:
            parser.error('--omit-pnr-json requires --no-bitstream')
        if args.normalize_record_ports and not args.no_bitstream:
            parser.error('--normalize-record-ports requires --no-bitstream')
        vhdl_libraries = None
        if args.vivado_vhdl_library_map:
            try:
                with open(args.vivado_vhdl_library_map, encoding='utf-8') as stream:
                    vhdl_libraries = json.load(stream)
            except (OSError, ValueError) as exc:
                parser.error(f'invalid Vivado VHDL library map: {exc}')
        run_fpga_flow(
            args.technology,
            files,
            constraint_file=args.constraint,
            top_module=top_module,
            get_reports=args.reports,
            clean=args.clean,
            report_path=args.report_path,
            include_dirs=include_dirs,
            synlig_args=shlex.split(args.synlig_args),
            fpga_slang_args=shlex.split(args.fpga_slang_args),
            fpga_latches=args.fpga_latches,
            nextpnr_args=shlex.split(args.nextpnr_args),
            nextpnr_timeout=args.nextpnr_timeout,
            write_pnr_json=not args.omit_pnr_json,
            normalize_record_ports=args.normalize_record_ports,
            frontend=args.fpga_frontend,
            slang_multi_unit=args.fpga_slang_multi_unit,
            slang_top_interface_ports=args.fpga_slang_top_interface_ports,
            classic_abc=args.fpga_classic_abc,
            vivado_systemverilog=args.vivado_systemverilog,
            vivado_vhdl_libraries=vhdl_libraries,
            vivado_vhdl_standard=args.vivado_vhdl_standard,
            vivado_shared_verilog_unit=args.vivado_shared_verilog_unit,
            top_params=args.top_params,
            defines=args.defines,
            bitstream=not args.no_bitstream,
        )
    else:
        if (args.vivado_vhdl_library_map or args.vivado_vhdl_standard != '08'
                or args.vivado_shared_verilog_unit):
            parser.error('Vivado VHDL options are only supported by the FPGA flow')
        if args.omit_pnr_json:
            parser.error('--omit-pnr-json is only supported by the FPGA flow')
        if args.normalize_record_ports:
            parser.error('--normalize-record-ports is only supported by the FPGA flow')
        run_asic_flow(
            args.technology,
            files,
            top_module=top_module,
            get_reports=args.reports,
            clean=args.clean,
            report_path=args.report_path,
            include_dirs=include_dirs,
            slang_args=[*shlex.split(args.slang_args),
                        *(f'-D{item}' for item in args.defines)],
            filelist=args.filelist,
            top_params=args.top_params,
        )


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'job':
        from scripts.phase1_cli import main as job_main
        sys.exit(job_main(sys.argv[2:]))
    main()
