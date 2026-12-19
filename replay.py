"""Two fixed mainstems and frozen September and December 2025 issues."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
from urllib.parse import quote, urlencode
import numpy as np
from netCDF4 import Dataset
from FloodForecast_UpperOhio_Replay import get, DATA, METADATA, FT3_TO_M3

sites={'03036500':4742165, '03290500':1825520}
PERIODS={
    'september':(9,(2,9,16,23),'2025-09-01T18:00:00Z/2025-09-24T00:00:00Z'),
    'december':(12,(2,3,4,5,6),'2025-12-01T18:00:00Z/2025-12-07T00:00:00Z'),
}

def fetch(member, issue):
    key=f"nwm.{issue:%Y%m%d}/medium_range_mem{member}/nwm.t00z.medium_range.channel_rt_{member}.f024.conus.nc"
    meta=json.loads(get(METADATA+quote(key,safe='')))
    raw=get(DATA+key)
    assert len(raw)==int(meta['size'])
    assert base64.b64encode(hashlib.md5(raw).digest()).decode()==meta['md5Hash']
    out={'key':key,'bytes':len(raw),'md5_base64':meta['md5Hash'],'sha256':hashlib.sha256(raw).hexdigest()}
    return out,raw

def decode(fetched, issue):
    out,raw=fetched
    with Dataset('memory',memory=raw) as nc:
        for name,target in [('reference_time',issue),('time',issue+timedelta(days=1))]:
            assert nc[name].units.startswith('minutes since 1970-01-01')
            assert np.asarray(nc[name][:]).item()==target.timestamp()/60
        assert nc['streamflow'].units=='m3 s-1'
        index=nc['feature_id'][:]
        stream={}
        for g,c in sites.items():
            i=np.flatnonzero(index==c)
            assert len(i)==1
            assert not np.ma.is_masked(nc['streamflow'][i[0]])
            stream[g]=float(nc['streamflow'][i[0]])
            assert np.isfinite(stream[g]) and stream[g]>=0
    return out,stream

def main():
    if not __debug__:
        raise RuntimeError("Archive integrity checks require a non-optimized Python run")
    parser=argparse.ArgumentParser(description='Replay public NOAA/USGS fixed two-gauge pilot')
    parser.add_argument('--season',choices=PERIODS,required=True)
    parser.add_argument('--issue-day',type=int,help='Test only one predetermined issue day')
    args=parser.parse_args()
    month,days,query_span=PERIODS[args.season]
    if args.issue_day is not None:
        if args.issue_day not in days:
            parser.error('issue day is not in the frozen pilot period')
        days=(args.issue_day,)
    obs={}
    records={}
    for g in sites:
        url='https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous/items?'+urlencode(
            dict(f='json',monitoring_location_id=f'USGS-{g}',parameter_code='00060',datetime=query_span,limit=4000))
        payload=get(url)
        j=json.loads(payload)
        assert not any(x.get('rel')=='next' for x in j['links'])
        data={}
        for feature in j['features']:
            p=feature['properties']
            if p['approval_status']!='Approved':continue
            assert p['unit_of_measure']=='ft^3/s'
            time=datetime.fromisoformat(p['time'])
            assert time not in data
            value=float(p['value'])
            if not np.isfinite(value) or value < 0:
                continue
            data[time]=value
        obs[g]=data
        records[g]={'query':url,'response_sha256':hashlib.sha256(payload).hexdigest(),
            'total_features':len(j['features']),'comid':sites[g],'rows':[]}
    manifest=[]
    for day in days:
        issue=datetime(2025,month,day,tzinfo=timezone.utc)
        start,end = issue-timedelta(hours=6),issue+timedelta(days=1)
        with ThreadPoolExecutor(max_workers=5) as pool:
            runs=list(pool.map(lambda m:fetch(m,issue),range(1,7)))
        runs=[decode(item,issue) for item in runs]
        manifest.extend(x[0] for x in runs)
        for g,record in records.items():
            if start not in obs[g] or end not in obs[g]:
                raise ValueError(f'{g} {issue.isoformat()}: missing approved exact persistence or target observation')
            p,y=obs[g][start],obs[g][end]
            x=np.asarray([r[1][g] for r in runs])
            score=float(np.mean(abs(x-y*FT3_TO_M3))-.5*np.mean(abs(x[:,None]-x)))
            record['rows'].append({'issue':issue.isoformat(),'members':x.tolist(),'persistence_ft3s':p,'observed_ft3s':y,
               'crps':score,'persistence_abs_error':abs(p-y)*FT3_TO_M3,'covered':bool(x.min()<=y*FT3_TO_M3<=x.max())})
    print(json.dumps({'objects':manifest,'sites':records},indent=2))
if __name__=='__main__':main()
