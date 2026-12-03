"""Compatibility wrapper for the Flask ``create-admin`` command."""

import sys

from vatem import create_app

if __name__ == "__main__":
    create_app().cli.main(args=["create-admin", *sys.argv[1:]], prog_name="create_admin.py")
