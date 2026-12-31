"""Offline CLI. No environment loading or provider calls."""
import argparse
import json
from pathlib import Path

from . import SCHEMAS, ConfigError, resolve, validate


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ConfigError("Duplicate JSON key")
        result[key] = value
    return result


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("schema").add_argument("kind", choices=SCHEMAS)
    for name in ("validate", "resolve"):
        command = commands.add_parser(name)
        command.add_argument("environment")
        command.add_argument("project", **({"nargs": "?"} if name == "validate" else {}))
    args = parser.parse_args()
    try:
        if args.command == "schema":
            print(json.dumps(SCHEMAS[args.kind], indent=2))
            return
        env = read(args.environment)
        if args.project:
            result = resolve(env, read(args.project))
            if args.command == "resolve":
                print(json.dumps(result, indent=2))
                return
        else:
            validate(env, SCHEMAS["Environment"])
        print("Valid offline configuration")
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
