"""scripts.seed_dev refuses the production server (CLAUDE.md "Environment notes")."""

import pytest

from scripts.seed_dev.seed import refuse_production


def test_refuses_the_production_host():
    with pytest.raises(SystemExit):
        refuse_production("http://192.168.1.50:8090")


def test_allows_a_local_backend():
    refuse_production("http://127.0.0.1:8000")
