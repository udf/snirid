from __future__ import annotations

import argparse
import asyncio
import logging

from .instance import snirid


def build_parser():
  parser = argparse.ArgumentParser(prog="snirid")
  parser.add_argument("--plugin-dirs", nargs="+", default=[], metavar="DIR")
  parser.add_argument(
    "--socket", default=None, help="Niri socket path (defaults to NIRI_SOCKET env variable)"
  )
  return parser


def main():
  args = build_parser().parse_args()
  logging.basicConfig(level=logging.INFO)
  asyncio.run(snirid.run(plugin_dirs=args.plugin_dirs, socket_path=args.socket))


if __name__ == "__main__":
  main()
