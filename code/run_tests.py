#!/usr/bin/env python
"""Runner cepat untuk menjalankan seluruh Unit Test Proyek 3 Mandiri UAS."""
import os
import sys

import django


def main() -> int:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'simplelms.test_settings')
    django.setup()
    from simplelms.test_settings import SingleProcessTestRunner

    runner = SingleProcessTestRunner(verbosity=2, interactive=False)
    labels = sys.argv[1:] or ['core.tests']
    failures = runner.run_tests(labels)
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
