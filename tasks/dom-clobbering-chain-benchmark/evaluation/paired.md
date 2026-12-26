# Matched badge controls

Baseline `321efae96226` · Google Chrome 156.0.8078.47 · one seeded round per page

The browser checks the preview, badge before Save and badge after Save. A signal means a recorded innerHTML flow. These fixed-color examples measure UI integrity and flow coverage only.

| Case | Expected | Browser | Baseline signal |
|---|---|---|---|
| named-reference | changed | changed | yes |
| named-control | preserved | preserved | no |
| explicit-reference | changed | changed | no |
| explicit-control | preserved | preserved | no |
| inherited-reference | changed | changed | no |
| inherited-control | preserved | preserved | no |
| mixed-reference | changed | changed | no |
| mixed-control | preserved | preserved | no |

Baseline, badge changed expected — 1/4 signaled, 0 inconclusive.

Baseline, badge preserved expected — 0/4 signaled, 0 inconclusive.

The mixed fixture uses explicit DOM selection and a private prototype. Neither inheritance fixture modifies a global prototype. No flow does not establish safety.
