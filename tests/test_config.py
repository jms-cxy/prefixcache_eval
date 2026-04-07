from pathlib import Path

from simulator.config import load_config


def test_load_config_reads_default_yaml():
    config = load_config(Path("configs/default.yaml"))
    assert config.global_bandwidth_gbps == 400
    assert config.per_ssu_bandwidth_gbps == 50
    assert config.chunk_size_mb == 10
    assert config.ssu_count == 32
    assert config.time_step_us == 10
    assert config.request_classes["short"].size_mb == 80
    assert config.policies["wrr"].class_weights == {"short": 10, "medium": 4, "long": 2}
    assert config.policies["mlfq_base"].service_quantum_ms == 1.6
    assert config.policies["mlfq_base"].boost_interval_ms == 25.6
    assert config.policies["mlfq_byte"].level_budgets_mb == [10, 20, 40, 80, 160, 320, 640]
    assert config.policies["mlfq_byte"].boost_interval_ms == 25.6
    assert config.policies["mlfq_base_opt"].level_quanta_ms == [1.6, 3.2, 6.4, 12.8, 25.6, 25.6, 25.6]
    assert config.policies["mlfq_base_opt"].aging_threshold_ms == 6.4
    assert config.policies["mlfq_base_opt"].same_level_class_weights == {"short": 4, "medium": 2, "long": 1}
    assert config.policies["mlfq_byte_opt"].level_budgets_mb == [8, 16, 32, 64, 128, 256, 512]
    assert config.policies["mlfq_byte_opt"].aging_threshold_ms == 8.0
    assert config.policies["mlfq_byte_opt"].same_level_class_weights == {"short": 4, "medium": 2, "long": 1}
    assert config.repetitions_by_arrival == {"poisson": 5, "uniform": 1}
