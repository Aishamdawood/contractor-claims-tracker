import pytest

from ctracker import Store, scan
from ctracker.generate import generate


@pytest.fixture(scope="session")
def tables():
    return generate(seed=11)


@pytest.fixture(scope="session")
def store(tables):
    return Store(tables)


@pytest.fixture(scope="session")
def alerts(store):
    return scan(store.progress, store.change_orders, store.claims)
