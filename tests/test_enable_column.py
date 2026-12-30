import importlib.util
import os
import sys
import types

import pytest

if importlib.util.find_spec("Crypto") is None:
    _crypto = types.ModuleType("Crypto")
    _crypto_random = types.ModuleType("Crypto.Random")
    _crypto_cipher = types.ModuleType("Crypto.Cipher")
    _aes = types.SimpleNamespace(block_size=16, MODE_CBC=2, new=lambda *args, **kwargs: None)
    _crypto_random.new = lambda: types.SimpleNamespace(read=lambda n: b"\x00" * n)
    _crypto_cipher.AES = _aes
    _crypto.Random = _crypto_random
    _crypto.Cipher = _crypto_cipher
    sys.modules.setdefault("Crypto", _crypto)
    sys.modules.setdefault("Crypto.Random", _crypto_random)
    sys.modules.setdefault("Crypto.Cipher", _crypto_cipher)

from reachlib.BaseREOSSHWorker import BaseREOSSHWorker  # noqa: E402
from reachlib.SSHWorkerConfig import (  # noqa: E402
    ENABLE_COLUMN_NAME,
    HOST_DISPLAY_FORMAT,
    HOSTS_INVENTORY_FILE,
    IP_OR_HOST_COLUMN,
    LAST_RUN_OUTPUT,
    LOGS_DIRECTORY,
    SIMULATION_MODE,
    config,
)


class DummyWorker(BaseREOSSHWorker):
    def __init__(self):
        super().__init__()
        self.simulated_hosts = []

    def show_header_confirmation(self):
        pass

    def run_simulation(self):
        self.simulated_hosts.append(self.host_or_ip)


@pytest.fixture
def make_worker(tmp_path, monkeypatch):
    orig = dict(config)
    yield_workers = []

    def _create(csv_content, enable_col=''):
        hosts_file = tmp_path / "hosts.csv"
        hosts_file.write_text(csv_content, encoding="utf-8")
        monkeypatch.setitem(config, HOSTS_INVENTORY_FILE, str(hosts_file))
        monkeypatch.setitem(config, IP_OR_HOST_COLUMN, "IP")
        monkeypatch.setitem(config, ENABLE_COLUMN_NAME, enable_col)
        monkeypatch.setitem(config, HOST_DISPLAY_FORMAT, "")
        monkeypatch.setitem(config, LOGS_DIRECTORY, str(tmp_path) + os.sep)
        monkeypatch.setitem(config, LAST_RUN_OUTPUT, "last.log")
        monkeypatch.setitem(config, SIMULATION_MODE, True)
        worker = DummyWorker()
        yield_workers.append(worker)
        return worker

    yield _create
    config.clear()
    config.update(orig)


def test_enable_column_skips_disabled_hosts(make_worker):
    csv_data = "\n".join(
        [
            "IP,Enabled",
            "10.0.0.1,Yes",
            "10.0.0.2,No",
            "10.0.0.3,true",
            "10.0.0.4,false",
            "10.0.0.5,y",
            "10.0.0.6,n",
            "10.0.0.7,",
            "10.0.0.8,maybe",
        ]
    )
    worker = make_worker(csv_data, enable_col="Enabled")
    worker.hosts_worker()
    assert worker.simulated_hosts == ["10.0.0.1", "10.0.0.3", "10.0.0.5"]
    assert worker.phost_count == 3


def test_enable_column_unset_keeps_all_hosts(make_worker):
    csv_data = "IP,Enabled\n10.0.0.1,No\n10.0.0.2,Yes\n"
    worker = make_worker(csv_data, enable_col="")
    worker.hosts_worker()
    assert worker.simulated_hosts == ["10.0.0.1", "10.0.0.2"]


def test_missing_enable_column_keeps_all_hosts(make_worker):
    csv_data = "IP,Hostname\n10.0.0.1,web1\n10.0.0.2,web2\n"
    worker = make_worker(csv_data, enable_col="Enabled")
    worker.hosts_worker()
    assert worker.simulated_hosts == ["10.0.0.1", "10.0.0.2"]
