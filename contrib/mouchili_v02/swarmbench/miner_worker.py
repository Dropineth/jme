"""JSON stdin/stdout worker for approved reference policies only."""
import json
import sys
from .policies_v2 import POLICIES_V2
from .schema_v2 import validate_output, validate_request


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in POLICIES_V2:
        raise SystemExit(2)
    request = json.load(sys.stdin)
    validate_request(request)
    output = POLICIES_V2[sys.argv[1]](request)
    validate_output(output, request)
    sys.stdout.write(json.dumps(output, allow_nan=False))


if __name__ == "__main__":
    main()
