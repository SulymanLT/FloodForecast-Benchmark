if not __debug__:
    raise RuntimeError("Run without -O so data integrity checks remain active.")

"""Replay frozen external-geography NOAA six-member f024 benchmark, 2–6 Dec 2025."""
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
from urllib.parse import quote, urlencode
from urllib.request import urlopen
import numpy as np
from netCDF4 import Dataset

COMID=4742165
FT3_TO_M3=0.028316846592
METADATA="https://storage.googleapis.com/storage/v1/b/national-water-model/o/"
DATA="https://storage.googleapis.com/national-water-model/"
USGS="https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous/items?"+urlencode(
    dict(f="json",monitoring_location_id="USGS-03036500",parameter_code="00060",
         datetime="2025-12-01T00:00:00Z/2025-12-08T00:00:00Z",limit=2000))
def get(url):
    for i in range(3):
        try:
            with urlopen(url,timeout=60) as r:return r.read()
        except OSError:
            if i==2:raise
def retrieve(d,m):
    k=f"nwm.202512{d:02d}/medium_range_mem{m}/nwm.t00z.medium_range.channel_rt_{m}.f024.conus.nc"
    meta=json.loads(get(METADATA+quote(k,safe="")))
    b=get(DATA+k)
    assert len(b)==int(meta["size"]) and base64.b64encode(hashlib.md5(b).digest()).decode()==meta["md5Hash"]
    return k,b,meta["md5Hash"]
def main():
    ub=get(USGS)
    o={}
    for f in json.loads(ub)["features"]:
        a=f["properties"]
        if a["approval_status"]!="Approved":continue
        assert a["unit_of_measure"]=="ft^3/s"
        t=datetime.fromisoformat(a["time"])
        assert t not in o
        o[t]=float(a["value"])*FT3_TO_M3
    rows=[]; manifest=[]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for d in range(2,7):
            issue=datetime(2025,12,d,tzinfo=timezone.utc)
            valid=issue+timedelta(days=1)
            pers=o[issue-timedelta(hours=6)]
            obs=o[valid]
            forecasts=[]
            for k,b,md5 in pool.map(lambda m:retrieve(d,m),range(1,7)):
                with Dataset("memory",memory=b) as nc:
                    ix=np.flatnonzero(nc["feature_id"][:]==COMID)
                    assert len(ix)==1
                    def t(x):
                        assert nc[x].units.startswith("minutes since 1970-01-01")
                        return np.asarray(nc[x][:]).item()
                    assert t("time")==valid.timestamp()/60 and t("reference_time")==issue.timestamp()/60
                    assert nc["streamflow"].units=="m3 s-1"
                    v=float(nc["streamflow"][ix[0]])
                    assert np.isfinite(v) and v>=0
                    forecasts.append(v)
                manifest.append(dict(key=k,sha256=hashlib.sha256(b).hexdigest(),md5_base64=md5,bytes=len(b)))
            x=np.asarray(forecasts)
            rows.append(dict(issue=issue.isoformat(),valid=valid.isoformat(),members=forecasts,observed=obs,
                        persistence=pers,crps=float(np.mean(abs(x-obs))-.5*np.mean(abs(x[:,None]-x))),
                        persistence_error=abs(pers-obs),covered=bool(x.min()<=obs<=x.max())))
    print(json.dumps(dict(reach=COMID,gauge="USGS-03036500",usgs_url=USGS,
       usgs_sha256=hashlib.sha256(ub).hexdigest(),verified_objects=manifest,rows=rows,
       mean_crps=float(np.mean([r["crps"] for r in rows])),
       mean_persistence_error=float(np.mean([r["persistence_error"] for r in rows])),
       covered=sum(r["covered"] for r in rows)),indent=2))
if __name__=="__main__":main()
