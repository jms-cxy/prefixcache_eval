from pathlib import Path

from simulator.config import load_config


def test_load_config_reads_default_yaml():
    config = load_config(Path("configs/default.yaml"))
    assert config.global_bandwidth_gbps == 400
    assert config.per_ssu_bandwidth_gbps == 50
    assert config.request_classes["short"].size_mb == 80
    assert config.policies["wrr"].class_weights == {"short": 10, "medium": 4, "long": 2}
