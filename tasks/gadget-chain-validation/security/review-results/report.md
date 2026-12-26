# Synthetic interaction review benchmark

Rule agreement measures implementation behavior. Scenario agreement measures agreement with the generated scenario. Neither measures real vulnerability detection.

| Group | Cases | Rule matches | Scenario matches | Wrong conclusive | Inconclusive |
|---|---:|---:|---:|---:|---:|
| overall | 1548 | 1548 | 225 | 60 | 1263 |
| layout/boundary | 312 | 312 | 45 | 12 | 255 |
| layout/first | 312 | 312 | 45 | 12 | 255 |
| layout/last | 312 | 312 | 45 | 12 | 255 |
| layout/middle | 312 | 312 | 45 | 12 | 255 |
| layout/single | 300 | 300 | 45 | 12 | 243 |
| scenario/coexisting | 516 | 516 | 75 | 20 | 421 |
| scenario/interrupted | 516 | 516 | 75 | 20 | 421 |
| scenario/joint | 516 | 516 | 75 | 20 | 421 |
| scope/dom_clobbering+prototype_pollution | 387 | 387 | 60 | 15 | 312 |
| scope/script_gadget+dom_clobbering | 387 | 387 | 60 | 15 | 312 |
| scope/script_gadget+dom_clobbering+prototype_pollution | 387 | 387 | 45 | 15 | 327 |
| scope/script_gadget+prototype_pollution | 387 | 387 | 60 | 15 | 312 |
| variant/absent_a | 60 | 60 | 0 | 0 | 60 |
| variant/absent_b | 60 | 60 | 0 | 0 | 60 |
| variant/blank_reviewer | 60 | 60 | 0 | 0 | 60 |
| variant/clean | 60 | 60 | 60 | 0 | 0 |
| variant/different_relationship | 60 | 60 | 0 | 0 | 60 |
| variant/empty_trace | 60 | 60 | 0 | 0 | 60 |
| variant/failed_run | 60 | 60 | 0 | 0 | 60 |
| variant/index_decimal | 60 | 60 | 0 | 0 | 60 |
| variant/index_empty | 60 | 60 | 0 | 0 | 60 |
| variant/index_huge | 60 | 60 | 0 | 0 | 60 |
| variant/index_negative | 60 | 60 | 0 | 0 | 60 |
| variant/index_too_large | 60 | 60 | 0 | 0 | 60 |
| variant/index_unicode | 60 | 60 | 0 | 0 | 60 |
| variant/irrelevant_field | 45 | 45 | 45 | 0 | 0 |
| variant/missing_basis | 60 | 60 | 0 | 0 | 60 |
| variant/missing_control | 60 | 60 | 0 | 0 | 60 |
| variant/missing_dom_clobbering | 45 | 45 | 0 | 0 | 45 |
| variant/missing_prototype_pollution | 45 | 45 | 0 | 0 | 45 |
| variant/missing_script_gadget | 45 | 45 | 0 | 0 | 45 |
| variant/padded | 60 | 60 | 60 | 0 | 0 |
| variant/quiet | 60 | 60 | 0 | 0 | 60 |
| variant/reused_reference | 60 | 60 | 0 | 0 | 60 |
| variant/same_reviewer | 60 | 60 | 0 | 0 | 60 |
| variant/shared_mislabel | 60 | 60 | 0 | 60 | 0 |
| variant/swap | 60 | 60 | 60 | 0 | 0 |
| variant/unknown_relationship | 60 | 60 | 0 | 0 | 60 |
| variant/wrong_record | 48 | 48 | 0 | 0 | 48 |
