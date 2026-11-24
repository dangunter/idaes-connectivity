###############################################################################
# PrOMMiS was produced under the DOE Process Optimization and Modeling
# for Minerals Sustainability (“PrOMMiS”) initiative, and is
# Copyright © 2024-2025 by the software owners: The Regents of the
# University of California, through Lawrence Berkeley National
# Laboratory, National Technology & Engineering Solutions of Sandia, LLC,
# Carnegie Mellon University, West Virginia University Research
# Corporation, University of Notre Dame, and Georgia Institute of
# Technology. All rights reserved.
###############################################################################
"""
Command-line program
"""

import argparse
from importlib.resources import files as imp_files
import logging
from pathlib import Path
import re
import shutil
import sys

# package
import idaes_connectivity.base as ic
from idaes_connectivity.const import OutputFormats, CONSOLE
from idaes_connectivity.version import VERSION

__author__ = "Dan Gunter (LBNL)"


SCRIPT_NAME = "idaes-conn"
_log = logging.getLogger(SCRIPT_NAME)


class MainError(Exception):
    pass


def infer_output_file(ifile: str, to_, source_type, mermaid_image_fmt=None):
    to_fmt = OutputFormats(to_)  # arg checked already
    if mermaid_image_fmt:
        ext = mermaid_image_fmt
    else:
        ext = {
            OutputFormats.MERMAID: "mmd",
            OutputFormats.CSV: "csv",
        }[to_fmt]
    if source_type == "module":
        i = len(ifile)  # use whole thing
    else:  # py or csv
        ifile = Path(ifile).name  # filename only
        i = ifile.rfind(".")
    if i > 0:
        filename = ifile[:i] + "." + ext
    else:
        filename = ifile + +"." + ext
    _log.info(f"No output file specified, using '{filename}'")
    return filename


def csv_main(args) -> int:
    """CLI function for creating a graph from connectivity matrix specifying units and streams.

    Args:
        args: Parsed args from ArgumentParser

    Returns:
        int: Code for sys.exit()
    """
    _log.info(f"_begin_ create from matrix. args={args}")

    fmt_opt = {"stream_labels": args.labels, "direction": args.direction}

    try:
        conn = ic.Connectivity(input_file=args.source)
        formatter = get_formatter(conn, args.to, args)
        formatter.write(args.ofile)
    except (RuntimeError, ic.DataLoadError) as err:
        _log.info("_end_ create from matrix status=error")
        raise MainError(str(err))
    _log.info("_end_ create from matrix")

    return args.ofile


def module_main(args) -> int:
    """CLI function for creating connectivity/graph from a Python model.

    Args:
        args: Parsed args from ArgumentParser

    Returns:
        int: Code for sys.exit()
    """
    _log.info("_begin_ create from Python model")
    options, conn_kw = _code_main(args)
    try:
        conn = ic.Connectivity(input_module=args.source, **conn_kw)
        formatter = get_formatter(conn, args.to, args, options=options)
        formatter.write(args.ofile)
    except (RuntimeError, ic.ModelLoadError) as err:
        _log.info("_end_ create from Python model status=error")
        raise MainError(str(err))
    _log.info("_end_ create from Python model")

    return args.ofile


def py_main(args) -> int:
    """CLI function for creating connectivity/graph from a Python module.

    Args:
        args: Parsed args from ArgumentParser
    Returns:
        int: Code for sys.exit()
    """
    _log.info(
        f"_begin_ create from Python script. source={args.source} ofile={args.ofile}"
    )
    options, conn_kw = _code_main(args)
    script_globals = {}
    old_argv = sys.argv
    sys.argv = [args.source]  # , *args.extra_args]
    try:
        try:
            with open(args.source, "r") as f:
                exec(f.read(), script_globals)
        except Exception as err:
            _log.info("_end_ create from Python module status=error")
            raise MainError(f"Executing Python file {err}")
            return -1
        try:
            model = eval(args.build, script_globals)()
        except Exception as err:
            _log.info("_end_ create from Python module status=error")
            raise MainError(f"Error evaluating Python file: {err}")
        try:
            conn = ic.Connectivity(input_model=model, **conn_kw)
            formatter = get_formatter(conn, args.to, args, options=options)
            formatter.write(args.ofile)
        except (RuntimeError, ic.ModelLoadError) as err:
            _log.info("_end_ create from Python model status=error")
            raise MainError(str(err))
    finally:
        sys.argv = old_argv
    _log.info("_end_ create from Python script")

    return args.ofile


def _code_main(args):
    options = {
        "stream_labels": args.labels,
        "direction": args.direction,
        "unit_class": args.unit_class,
    }
    conn_kw = {}
    if args.fs is not None:
        conn_kw["model_flowsheet_attr"] = args.fs
    if args.build:
        conn_kw["model_build_func"] = args.build
    return options, conn_kw


def get_formatter(conn: object, fmt: str, args, options=None) -> ic.Formatter:
    options = {} if options is None else options
    fmt = fmt.lower().strip()
    if fmt == OutputFormats.CSV.value:
        clazz = ic.CSV
    elif fmt == OutputFormats.MERMAID.value:
        if args.mmdc:
            clazz = ic.MermaidImage
            mmdc_extra = []
            for key in ("scale",):  # allow others later
                value = getattr(args, f"image_{key}", None)
                if value:
                    mmdc_extra.append(f"--{key}")
                    mmdc_extra.append(str(value))
            options["mmdc"] = {"bin": args.mmdc_bin, "options": mmdc_extra}
        else:
            clazz = ic.Mermaid
    elif fmt == OutputFormats.HTML.value:
        clazz = ic.MermaidHtml
    else:
        raise ValueError(f"Unrecognized output format: {fmt}")

    return clazz(conn, **options)


USAGE = f"""
This script generates connectivity information from models,
or graphs of the model structure from connectivity information,
or both together -- i.e. graphs of the model structure from the model.

It has two main 'modes': csv and module.

The *csv* mode starts from a connectivity matrix stored in a file, and 
generates input for a graph drawing program that can be
rendered as a simple diagram of the flowsheet. Available graph outputs are:

- mermaid: Produce the graph in Mermaid format (see http://mermaid.js.org/)

The *module* mode starts from a Python module, calls its 'build()' function to
build a model, then either (a) writes out the connectivity CSV for that model, or
(b) generates graph drawing input as in the csv mode above. The (b) option
is a convenience and is equivalent to generating the CSV file then running again
in 'csv' mode with that file as input, which will be shown below.

You can explicitly indicate the mode with the --type/-t argument, though the
program will try to infer it as well (anything ending in ".csv" will be assumed to
be a CSV file, for example).

Example command-lines (showing the two modes):

    # Generate the connectivity matrix in uky_conn.csv
    {SCRIPT_NAME} prommis.uky.uky_flowsheet -O uky_conn.csv --to csv

    # Print the MermaidJS diagram to the console instead of to a file
    {SCRIPT_NAME}  uky_conn.csv --to mermaid --output-file "-"

The connectivity matrix format is:

    |Arcs |Unit 1|Unit 2|...|Unit N|
    |-----|------|------|---|------|
    |Arc1 |-1    |0     |...|0     |
    |Arc2 | 0    |1     |...|0     |
    |...  | ...  |...   |...|...   |
    |ArcN | 0    |1     |...|0     |

Where each cell at the intersection of an Arc (row i) and Unit (column j)
is either:
  *  -1 meaning Arc(i) is an outlet of Unit(j), 
  *  1 meaning Arc(i) is an inlet for Unit(j),
  *  0 meaning there is no connection

"""


def _add_log_options(parser: argparse.ArgumentParser) -> None:
    """Add logging-specific options to the argument parser

    Args:
        parser (argparse.ArgumentParser): Parser to modify
    """
    parser.add_argument("-q", "--quiet", action="store_true", help="Minimal logging")
    parser.add_argument(
        "-v",
        action="count",
        dest="vb",
        default=0,
        help="Increase verbosity (repeatable)",
    )


def _process_log_options(module_name: str, args: argparse.Namespace) -> logging.Logger:
    log = logging.getLogger(module_name)
    if not log.handlers:
        h = logging.StreamHandler()
        fmt = "[{levelname}] {asctime} ({name}) {message}"
        h.setFormatter(logging.Formatter(fmt, style="{"))
        log.addHandler(h)
        log.propagate = False  # otherwise we get 2 copies
    if args.quiet:
        log.setLevel(logging.CRITICAL)
    else:
        log.setLevel(
            (logging.ERROR, logging.WARNING, logging.INFO, logging.DEBUG)[
                min(args.vb, 3)
            ]
        )
    return log


def main(command_line=None):
    global _log

    p = argparse.ArgumentParser(
        description="Process and/or generate model connectivity information"
    )
    p.add_argument("--usage", action="store_true", help="Print usage with examples")
    # set nargs=? so --usage works without any other argument; though
    # this will require more checks later
    p.add_argument(
        "source",
        help="Source file or module",
        metavar="FILE.csv or SCRIPT.py or MODULE",
        nargs="?",
    )
    p.add_argument(
        "--type",
        "-t",
        choices=("csv", "module", "py"),
        help="Build source type: csv=CSV file, module=Python module, py=Python script",
        default=None,
    )
    p.add_argument(
        "-O",
        "--output-file",
        dest="ofile",
        help=f"Output file",
        default=None,
    )
    output_format_choices = sorted((f.value for f in OutputFormats))
    p.add_argument(
        "--to",
        help="Output format for graph (default=csv)",
        choices=output_format_choices,
        default=None,
    )
    p.add_argument(
        "--fs",
        help="Name of flowsheet attribute on model object (default=fs)",
        default="fs",
    )
    p.add_argument(
        "--build",
        help="Name of build function in module (default=build)",
        default="build",
    )
    p.add_argument(
        "--labels", "-L", help="Add stream labels to diagram", action="store_true"
    )
    p.add_argument(
        "--direction",
        "-D",
        help="Direction of diagram",
        choices=("LR", "TD"),
        default="LR",
    )
    p.add_argument(
        "--version", help="Print version number and quit", action="store_true"
    )
    p.add_argument(
        "--png",
        action="store_true",
        help="Use mermaid-cli tool (mmdc) to generate  a PNG image file directly",
    )
    p.add_argument(
        "--svg",
        action="store_true",
        help="Use mermaid-cli tool (mmdc) to generate a SVG image file directly",
    )
    p.add_argument(
        "--image-scale",
        help="For Mermaid images, scale diagram size by an integer factor",
        default=1,
        type=int,
    )
    p.add_argument(
        "--unit-class",
        action="store_true",
        help="For Mermaid diagrams, append the component's class name",
    )
    _add_log_options(p)

    if command_line:
        args = p.parse_args(command_line)
    else:
        args = p.parse_args()

    # Initialize the logger
    _log = _process_log_options("idaes_connectivity", args)

    # Do something besides the diagram
    if args.version:
        print(VERSION)
        return 0
    if args.usage:
        print(USAGE)
        return 0

    # Process Mermaid image options
    args.mmdc, mmd_img_fmt = None, None
    if args.png and args.svg:
        p.error("Arguments --svg and --png conflict")
    if args.png:
        # set pseudo-arg 'mmdc' and also image format
        args.mmdc, mmd_img_fmt = True, "png"
    elif args.svg:
        args.mmdc, mmd_img_fmt = True, "svg"

    # Generate the diagram
    if args.source is None:
        print("File or module source is required. Try --usage for details.\n")
        p.print_help()
        return 2
    if args.type is None:
        main_method = None
        if args.source.lower().endswith(".csv"):
            path = Path(args.source)
            if not path.exists():
                print(
                    f"Source looks like a CSV file, but does not exist: "
                    f"{args.source}"
                )
                return 2
            main_method, source_type = csv_main, "csv"
        elif args.source.lower().endswith(".py"):
            path = Path(args.source)
            if not path.exists():
                print(
                    f"Source looks like a Python file, but does not exist: "
                    f"{args.source}"
                )
                return 2
            main_method, source_type = py_main, "py"
        elif "/" in args.source:
            path = Path(args.source)
            if path.exists():
                _log.warning(
                    "File path given, but suffix is not .csv; assuming CSV mode"
                )
                main_method, source_type = csv_main, "csv"
            else:
                print(f"Source looks like file path, but does not exist: {args.source}")
                return 2
        else:
            m = re.match(
                r"[a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*", args.source
            )
            if (m is None) or m.span() != (0, len(args.source)):
                print(
                    f"Source looks like a module name, but is not valid: {args.source}"
                )
                return 2
            main_method, source_type = module_main, "module"
    else:
        if args.type == "csv":
            if not Path(args.source).exists():
                print(f"Source file path does not exist: {args.source}")
                return 2
            main_method = csv_main
        elif args.type == "py":
            main_method = py_main
        elif args.type == "module":
            main_method = module_main
        source_type = args.type

    if args.to is None:
        if main_method is csv_main or args.mmdc:
            args.to = OutputFormats.MERMAID.value
        else:
            args.to = OutputFormats.CSV.value
    if args.mmdc:
        if args.to == OutputFormats.MERMAID.value:
            mmdc_bin = ic.MermaidImage.find_mmdc()
            if mmdc_bin is None:
                p.error(
                    "Could not find command-line program 'mmdc' from mermaid-cli.\n"
                    "This program can be installed with the node package manager: npm install -g @mermaid-js/mermaid-cli\n"
                    "For more information, see https://github.com/mermaid-js/mermaid-cli\n"
                    "For more information about the node package manager (NPM) see https://www.npmjs.com/"
                )

        else:
            p.error(
                f"Argument --mmdc only works for MermaidJS output, selected format is '{args.to}'"
            )
        # we are doing Mermaid, we have a mmdc_bin, so stash it in the 'args' and carry on
        args.mmdc_bin = mmdc_bin

    # figure out output file if not given
    if args.ofile is None:
        if args.mmdc:
            args.ofile = infer_output_file(
                args.source, args.to, source_type, mermaid_image_fmt=mmd_img_fmt
            )
        else:
            args.ofile = sys.stdout
    elif args.ofile == CONSOLE:
        args.ofile = sys.stdout

    try:
        output_file = main_method(args)
    except MainError as err:
        print(f"Error creating output: {err}")
        return 1

    if output_file is not sys.stdout:
        print(f"Output in: {output_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
