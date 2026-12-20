from dhundh import config


def test_config():
    assert config.STATION== "VIDP"
    assert config.NETWORK== "IN__ASOS"
    assert config.SAMPLE_START== "2019-10-01T00:00:00Z"
    assert config.SAMPLE_END== "2020-03-01T00:00:00Z"
    assert config.RAW_DIR== "data/raw"
    assert config.DATA_COLUMNS== "vsby,metar"
    assert len(config.WINTERS)== 14
