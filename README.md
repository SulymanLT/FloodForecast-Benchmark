# Upper Ohio streamflow forecasts at a 24-hour lead

**The six-member ensemble beat persistence on average in both panels. Omitting one issue could reverse the September comparison. All 18 observations fell outside the ensemble range.**

![Upper Ohio | Mean continuous ranked probability score (m³/s), lower is better](comparison.svg)

[Summary table](summary.csv) · [Check the calculations](check.py) · [Research portfolio](https://github.com/SulymanLT/flood-infrastructure-research)

The observed flow fell outside a six-member ensemble that often had little spread. All six forecasts coincided in 12 of the 18 cases. Dropping one issue at a time gave fair-score differences against persistence of −3.62 to +1.65 m³/s in September and −12.12 to −8.70 m³/s in December. Negative values favour the ensemble. These ranges measure sensitivity to the choice of dates.

## Check the result

Run `python check.py` with Python 3.10 or later to check the summary checksum and table structure and redraw the figure without network access. After the full workflow below, run the following from the repository root to compare your new results with those aggregates.

```sh
python sensitivity.py --september september.json --december december.json > scores.json
python check.py scores.json
```

## Methods and reproduction

A two-gauge, two-period source replay of NOAA National Water Model streamflow forecasts and USGS observations, not an evaluation across representative floods or a calibration study. All nine issues were fixed within their original pilot definitions. We compare forecast CRPS with a point-mass persistence forecast using observations six hours before issuance and exact approved observations at +24 h.

```shell
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python replay.py --season september --issue-day 2 > smoke.json
python replay.py --season september > september.json
python replay.py --season december > december.json
```

Requires Python 3.12 and internet; September/December download 24/30 NOAA NetCDF objects. The pilot verifies provider byte size and MD5, internal issue and valid times, required COMIDs, physical units, and exact observation timestamps. JSON records source hashes; the USGS request envelope can change independently of the reported values. No raw provider data, extracted arrays or private history are in this repository.

Sources: [NOAA National Water Model](https://water.noaa.gov/about/nwm), [NOAA operational forecast archive](https://console.cloud.google.com/storage/browser/national-water-model), and [USGS continuous observations](https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous); stations [03036500](https://waterdata.usgs.gov/monitoring-location/USGS-03036500/) and [03290500](https://waterdata.usgs.gov/monitoring-location/USGS-03290500/). No rights to redistribute third-party data are asserted.

## Optional offline reviewer visual

After creating both complete JSON outputs, run:
```shell
python render_review.py --september september.json --december december.json --output review.html
```
Open the self-contained HTML locally. It displays paired issue errors, ensemble
range versus verification, and accessible detail tables in raw m³/s. No extra
packages, network, or remote assets are needed to render. A smoke-test receipt
is deliberately rejected because it does not cover the full issue panel.


### Score and issue-deletion sensitivity
Run `python sensitivity.py --september september.json --december december.json` after the two complete replays. It independently verifies the empirical CRPS, persistence absolute error and inclusive member range, then adds a [fair-score](https://doi.org/10.1002/qj.2270) sensitivity with the ordered cross-member denominator n(n−1) rather than n² (six members; duplicated members count as ties, not missing members). The ordinary empirical CRPS is the primary score for the delivered finite ensemble; the fair alternative is a sensitivity commonly interpreted as an estimator of a latent-distribution score under exchangeable sampling, an assumption not established for these members.

Negative differences to persistence favor the ensemble. The range after deleting one issue removes both gauges together in the pooled summary. It is descriptive influence analysis, **not a confidence interval**; time-adjacent December issues and gauge cases are not independent. Persistence uses a gauge value stamped −6 h, but archive approval is retrospective, not evidence the measurement was available before issue. Observed zero range coverage is descriptive, not a calibration verdict.

## Attribution

Sulyman Lukman Oluwatoyin · Department of Railway Engineering, University of Abuja · [ORCID](https://orcid.org/0009-0009-7205-2823)

Research pilot, December 2026. Cite the repository URL and commit used. Original code is shared for inspection with no additional reuse license granted. Source providers retain their rights. The summary contains aggregate research results only.
