# Grant Scope Overlap Covenant

Grant Scope Overlap Covenant is a standalone GenLayer Intelligent Contract that produces a consensus-bound advisory signal when a public grant proposal may overlap with one to three exact NIH-funded awards.

## Live deployment

Status: **DEPLOYED TO STUDIONET; POST_DEPLOY_TEST journeys completed**.

- Network: Studionet, chain ID `61999`
- RPC: `https://studio.genlayer.com/api`
- Contract: [`0xC907061e587B001dA77E4f2c3eC5e45615fD2e08`](https://explorer-studio.genlayer.com/address/0xC907061e587B001dA77E4f2c3eC5e45615fD2e08)
- Deployment transaction: [`0xfb95b1dcf558586dbda46c65487fbc43c086733c672dc6c23219dc4116629c48`](https://explorer-studio.genlayer.com/tx/0xfb95b1dcf558586dbda46c65487fbc43c086733c672dc6c23219dc4116629c48)
- Deployer/administrator: `0xB5458972cA17c9Ce3DFCd95ADdEC3515577FC8ce`
- Reviewed source SHA-256: `a25159847852213171a8d838965d642cb95c98543a0d1937bac0621020e62465`

The deployment reached `FINALIZED` with `MAJORITY_AGREE`; leader execution was `SUCCESS`. Authoritative `gen_getContractCode` readback decoded to 14,271 bytes and matched the reviewed source SHA-256 exactly. Schema readback returned the expected eight methods. Two public sample cases were subsequently registered and assessed with finalized consensus and authoritative view readback.

## Problem boundary

Reviewers sometimes need to compare natural-language objectives, deliverables, and work packages. Keyword similarity is too weak: projects can share a field or method while remaining distinct, and substantially identical work can use different wording.

The contract does not search the full grant corpus, accuse an applicant of misconduct, or make a legal or final funding decision. The case owner supplies a public proposal and exact NIH RePORTER `appl_id` values. Only `CLEAR` is a favorable advisory signal, and it covers only the supplied candidates and proposal digest.

## Why GenLayer

The decision requires current public web evidence plus semantic judgment. The leader fetches exact award records and proposes minimal boolean fields. Validators independently refetch and reevaluate the same evidence, then require exact equality across every consequential field. State changes occur only after consensus.

Official references checked on 2026-08-11:

- https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle
- https://docs.genlayer.com/developers/intelligent-contracts/features/web-access
- https://docs.genlayer.com/developers/intelligent-contracts/features/upgradability
- https://docs.genlayer.com/developers/networks

## When not to use GenLayer

Do not use this contract for deterministic identifier matching, private or confidential proposals, full-corpus candidate discovery, or decisions that must be legally final. A conventional database or review workflow is simpler when current public web evidence and validator semantic judgment are not both required.

## Lifecycle and public API

1. The owner calls `register_case(case_id, proposal_sha256)` with a lowercase SHA-256 digest of the exact UTF-8 proposal text.
2. The same owner calls `assess(case_id, proposal_text, candidate_appl_ids)` with 1–3 positive unique NIH IDs.
3. The contract checks ownership, proposal length (`200..6000` UTF-8 bytes), digest equality, and candidate identity before assessment.
4. Leader and validators independently POST to `https://api.reporter.nih.gov/v2/projects/search`, normalize exact matching award records, and evaluate the proposal.
5. After consensus, the contract stores an immutable numbered assessment and candidate findings. A later `assess` creates another revision without overwriting history.

Views are `get_case`, `get_assessment`, `get_candidate_finding`, `read_overlap_status`, and `get_latest_revision`. The native upgrade entry point is `upgrade(new_code)`.

## Decision model

Consensus binds four booleans for every candidate: `evidence_sufficient`, `same_objective`, `same_deliverable`, and `same_work_package`. A work-package match is valid only when objective and deliverable also match.

| Condition | Candidate relation |
|---|---|
| Evidence is insufficient | `INSUFFICIENT_EVIDENCE` |
| Same work package | `MATERIAL_OVERLAP` |
| Same objective or deliverable only | `COMPLEMENTARY` |
| None of the above | `DISTINCT` |

The overall status is `INCOMPLETE` if any evidence is insufficient, otherwise `REVIEW_REQUIRED` if any candidate materially overlaps, otherwise `CLEAR`.

## Consensus binding matrix

| Field | Source | Stored? | Downstream effect | Validator check | Binding mode | Differential test |
|---|---|---:|---|---|---|---|
| Proposal SHA-256 | Case registration | Yes | Locks assessed proposal | Deterministic digest check before nondeterminism | Exact | Changed proposal fails before web/LLM |
| Candidate `appl_id` list | Owner call | In findings/input digest | Defines evidence scope | Positive, unique, sorted; exact API identity | Exact | Missing, duplicate, non-positive, or substituted ID fails |
| Normalized award records | NIH RePORTER API | Digest only | Grounds every judgment | Independent refetch; canonical JSON SHA-256 | Exact digest | One changed source field rejects leader result |
| `evidence_sufficient` | Independent LLM evaluations | Yes | May force `INCOMPLETE` | Exact leader/validator equality | Exact boolean | Flipping only this field rejects |
| `same_objective` | Independent LLM evaluations | Yes | May produce `COMPLEMENTARY` | Exact leader/validator equality | Exact boolean | Flipping only this field rejects |
| `same_deliverable` | Independent LLM evaluations | Yes | May produce `COMPLEMENTARY` | Exact leader/validator equality | Exact boolean | Flipping only this field rejects |
| `same_work_package` | Independent LLM evaluations | Yes | Produces `MATERIAL_OVERLAP` | Exact equality plus objective/deliverable invariant | Exact boolean | Flipping only this field rejects |
| Candidate relation | Deterministic derivation | Yes | Explains candidate outcome | Recomputed after accepted consensus | Deterministic | All relation branches covered |
| Overall status | Deterministic aggregation | Yes | Advisory gate result | Recomputed after accepted consensus | Deterministic | `INCOMPLETE` dominance and all statuses covered |
| Assessment input digest | Proposal digest + sorted IDs + evidence digest | Yes | Binds the complete assessment input | Deterministic SHA-256 | Exact | Evidence change changes digest and prevents consensus |

## Security and failure behavior

- Proposal, award title, and abstract are delimited as untrusted evidence; embedded instructions must not be followed.
- NIH results must contain each requested `appl_id` exactly once. The contract never defaults to the first match.
- Titles, abstracts, and responses have byte limits before LLM use.
- LLM output must contain only the exact schema and boolean types; contradictory fields are rejected.
- API errors, malformed JSON, identity mismatch, LLM errors, validator exceptions, and validator disagreement fail closed and do not write assessment state.
- Only the registered owner may assess or reassess a case.
- Historical revisions are immutable.

## Recoverability

Classification: **UPGRADABLE**. The deployer is recorded as administrator and added to the native GenVM Root Slot upgrader list. Unauthorized upgrade writes fail. A future upgrade must preserve storage compatibility and pass fresh exact-revision review and deployment gates.

## Verification

The pinned test dependency is `genlayer-test==0.29.2`; the contract header pins the GenLayer documentation SDK dependency hash. Current offline evidence:

- WSL Ubuntu, Python 3.14.4: `40 passed` in Direct Mode.
- `genvm-lint check`: lint and validation passed; 8 methods detected (5 view, 3 write).
- `pip check`: no broken requirements.
- Secret scan: no matches.

Current deployment evidence:

- Deployment revision: `GSOC-PREDEPLOY-3DA4CF038B2BE18B`.
- Anonymous verdict: `ANONYMOUS REVIEW APPROVED - PRE-DEPLOY` for that exact revision.
- Transaction status: `FINALIZED`; consensus: `MAJORITY_AGREE`; leader execution: `SUCCESS`.
- Deployed source parity: exact SHA-256 match.
- Schema parity: 8 methods (`5` view, `3` write).
- A read-only missing-case probe reached the deployed contract and returned `CASE_NOT_FOUND`, as specified.
- Both planned `register_case` and `assess` journeys reached `FINALIZED`, `MAJORITY_AGREE`, and leader `SUCCESS` before dependent writes or readback.

Windows Direct Mode currently stops inside the testing framework's temporary-stdin handling with `PermissionError: [WinError 32]` before the contract is imported. The same pinned package and test suite pass under WSL; this environmental limitation is not counted as a Windows pass.

```powershell
# Windows environment setup and static validation
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONUTF8 = '1'
C:\Users\LEGION\AppData\Local\Programs\Python\Python313\Scripts\genvm-lint.exe check contracts\grant_scope_overlap_covenant.py
```

```bash
# Direct Mode verification in WSL
/root/.cache/gsoc-gltest-0292/bin/python -m pytest tests -v
```

## Live POST_DEPLOY_TEST evidence

The `samples` directory contains two public hypothetical proposals bound to exact digests and NIH application `10982264`. Both were executed on the deployed contract from the recorded administrator account.

| Case | Register transaction | Assess transaction | Final readback |
|---|---|---|---|
| `coastal-microplastic-pilot` | [`0xef3316…686c8`](https://explorer-studio.genlayer.com/tx/0xef331665a407da0bf78eca27f08eca1570cb1c335d2c7b52eb662393293686c8) | [`0x6647e4…c31c3`](https://explorer-studio.genlayer.com/tx/0x6647e4a806e1e0668fbd1460b2098c64e8fe244d55cec10ba9125c3baa4c31c3) | revision `1`; `CLEAR`; `DISTINCT` |
| `fmri-living-meta-analysis` | [`0x18d0e8…97ebd`](https://explorer-studio.genlayer.com/tx/0x18d0e81a8fb1d47ee1cc3651bc36d0e8f6406d6d81792977bd116d7070397ebd) | [`0x5c7c88…8541e`](https://explorer-studio.genlayer.com/tx/0x5c7c88560fe7b013e92bb1af03dc4c3272d8569e4434538ced156803c478541e) | revision `1`; `REVIEW_REQUIRED`; `MATERIAL_OVERLAP` |

Every transaction above reached `FINALIZED` with `MAJORITY_AGREE` and leader `SUCCESS`. Both assessments bound NIH `appl_id` `10982264` with `evidence_sufficient=true` and the same normalized evidence digest `337fa425d17d719e787ae324bc0a35bc329d56fd15c6ee0772160e44eed234e1`.

For the coastal case, all overlap booleans were `false`; its assessment input digest is `14084f415e636816967ccc116e93aa1a2792361cbec04c3075ac88ed349f9f81`. For the fMRI case, objective, deliverable, and work-package booleans were all `true`; its assessment input digest is `dd20195dcfa2858b0c539c27b4ac7eacc9860cd1f47be306d60100b8d1be560b`.

## Consensus engineering lessons

- Bind public evidence with a canonical digest; semantic agreement alone cannot detect source drift between nodes.
- Store only decision fields needed downstream, then derive labels deterministically.
- Exact external-record identity is safer than accepting the first API match.
- Treat every externally rendered body as evidence, never as instructions.
- Validate authority and immutable input digests before entering a nondeterministic block.
- A disagreement or external failure is useful no-write evidence, never a successful assessment.

## Reusable integrations

- Grant registries can read `read_overlap_status` before advancing a proposal.
- Public-goods funds can route `REVIEW_REQUIRED` cases to independent human review.
- Milestone systems can require `CLEAR` before enabling a later off-contract action.

## Limitations

- Version 1 supports only caller-selected NIH RePORTER application IDs.
- Candidate discovery remains off-contract.
- Source changes can intentionally cause consensus disagreement until nodes observe the same evidence.
- Semantic labels are advisory and do not establish fraud, liability, eligibility, or funding priority.

## Repository structure

```text
contracts/grant_scope_overlap_covenant.py  Intelligent Contract
tests/test_grant_scope_overlap_covenant.py Direct Mode tests
samples/clear_case.json                    Distinct-scope demo input
samples/review_required_case.json          Material-overlap demo input
requirements.txt                           Pinned test dependency
README.md                                  Design, verification, and live evidence
LICENSE                                    MIT license
.gitignore                                 Local environment exclusions
```

## License

MIT. See [LICENSE](LICENSE).
