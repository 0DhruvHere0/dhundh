import time
from dhundh.data_sources import iem_asos as asos_client
def test_build_query():
    url= asos_client.build_query("VIDP", "s", "e")
    assert url== "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=VIDP&sts=s&ets=e"
    url= asos_client.build_query("VIDP", "s", "e", data="vsby,metar", network="IN__ASOS")
    assert "station=VIDP" in url
    assert "network=IN__ASOS" in url
    assert "data=vsby,metar" in url
def test_cache_path_for():
    path= asos_client.cache_path_for("VIDP", "s", "e", "vsby,metar")
    assert path.name== "VIDP_s_e_vsby_metar.csv"
    path= asos_client.cache_path_for("VIDP", "s", "e")
    assert path.name== "VIDP_s_e.csv"
def test_parse_rows():
    text= "station,valid,vsby,metar\nVIDP,1,1/2SM,VIDP 150000Z"
    rows= asos_client.parse_rows(text)
    assert rows[0]["vsby"]== "1/2SM"
def test_fetch_csv_cache(tmp_path):
    path= tmp_path/"x.csv"
    path.write_text("a,b\n1,2")
    text= asos_client.fetch_csv("http://x", path)
    assert text== "a,b\n1,2"
def test_fetch_csv_error(tmp_path, monkeypatch):
    import dhundh.data_sources.iem_asos as client
    monkeypatch.setattr(client, "_last_request", time.time())
    class R:
        status_code= 500
    monkeypatch.setattr(client.requests, "get", lambda url, timeout: R())
    try:
        asos_client.fetch_csv("http://x", tmp_path/"c.csv")
        assert False
    except RuntimeError as e:
        assert "HTTP 500" in str(e)
