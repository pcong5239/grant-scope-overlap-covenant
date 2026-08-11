import hashlib
import json

import pytest


CONTRACT = "contracts/grant_scope_overlap_covenant.py"
CASE_ID = "neuro-map-2026"
APPL_ID_A = 10982264
APPL_ID_B = 10982265
PROPOSAL = (
    "This public proposal will build and validate an open workflow for mapping "
    "published neuroscience findings into a structured evidence graph. The work "
    "will produce a documented dataset, a reproducible analysis pipeline, and a "
    "public benchmark. It focuses on transparent synthesis rather than clinical "
    "decision making, and all outputs will be released for independent review."
)
PROPOSAL_DIGEST = hashlib.sha256(PROPOSAL.encode()).hexdigest()
URL_PATTERN = r"api\.reporter\.nih\.gov/v2/projects/search"
PROMPT_PATTERN = r"GRANT_SCOPE_OVERLAP_V1"


def api_body(ids=(APPL_ID_A,)):
    results = []
    for appl_id in ids:
        results.append(
            {
                "appl_id": appl_id,
                "project_num": f"2R01MH{appl_id}-01",
                "project_title": f"Award {appl_id}",
                "abstract_text": (
                    "This funded award develops a public neuroscience analysis "
                    "resource with defined objectives and deliverables."
                ),
            }
        )
    return json.dumps({"meta": {"total": len(results)}, "results": results})


def llm_body(
    ids=(APPL_ID_A,),
    *,
    sufficient=True,
    objective=False,
    deliverable=False,
    work_package=False,
):
    return json.dumps(
        {
            "findings": [
                {
                    "appl_id": appl_id,
                    "evidence_sufficient": sufficient,
                    "same_objective": objective,
                    "same_deliverable": deliverable,
                    "same_work_package": work_package,
                }
                for appl_id in ids
            ]
        }
    )


def deploy_case(direct_deploy):
    contract = direct_deploy(CONTRACT)
    contract.register_case(CASE_ID, PROPOSAL_DIGEST)
    return contract


def mock_reporter(direct_vm, response):
    direct_vm.mock_web(URL_PATTERN, {"method": "POST", **response})


def mock_assessment(direct_vm, ids=(APPL_ID_A,), **decision):
    mock_reporter(direct_vm, {"status": 200, "body": api_body(ids)})
    direct_vm.mock_llm(PROMPT_PATTERN, llm_body(ids, **decision))


def test_register_case_and_unassessed_views(direct_deploy, direct_owner):
    contract = deploy_case(direct_deploy)
    case = contract.get_case(CASE_ID)
    assert case.owner.as_bytes == direct_owner
    assert case.proposal_sha256 == PROPOSAL_DIGEST
    assert int(case.latest_revision) == 0
    assert contract.read_overlap_status(CASE_ID) == "UNASSESSED"


@pytest.mark.parametrize(
    "case_id",
    ["", "Uppercase", "bad space", "bad:separator", "a" * 65],
)
def test_case_id_validation(direct_deploy, direct_vm, case_id):
    contract = direct_deploy(CONTRACT)
    with direct_vm.expect_revert("CASE_ID_INVALID"):
        contract.register_case(case_id, PROPOSAL_DIGEST)


def test_duplicate_case_and_bad_digest_rejected(direct_deploy, direct_vm):
    contract = direct_deploy(CONTRACT)
    with direct_vm.expect_revert("PROPOSAL_DIGEST_INVALID"):
        contract.register_case(CASE_ID, "ABC")
    contract.register_case(CASE_ID, PROPOSAL_DIGEST)
    with direct_vm.expect_revert("CASE_ALREADY_EXISTS"):
        contract.register_case(CASE_ID, PROPOSAL_DIGEST)


def test_only_case_owner_can_assess(
    direct_deploy, direct_vm, direct_alice, direct_bob
):
    direct_vm.sender = direct_alice
    contract = deploy_case(direct_deploy)
    before = contract.get_case(CASE_ID)
    with direct_vm.prank(direct_bob):
        with direct_vm.expect_revert("UNAUTHORIZED"):
            contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])
    after = contract.get_case(CASE_ID)
    assert after == before
    assert contract.read_overlap_status(CASE_ID) == "UNASSESSED"


def test_digest_mismatch_fails_before_nondeterminism(direct_deploy, direct_vm):
    contract = deploy_case(direct_deploy)
    with direct_vm.expect_revert("PROPOSAL_DIGEST_MISMATCH"):
        contract.assess(CASE_ID, PROPOSAL + " changed", [APPL_ID_A])
    assert contract.read_overlap_status(CASE_ID) == "UNASSESSED"


@pytest.mark.parametrize(
    "ids,error",
    [([], "CANDIDATE_COUNT_INVALID"), ([1, 2, 3, 4], "CANDIDATE_COUNT_INVALID"), ([1, 1], "CANDIDATE_ID_INVALID"), ([0], "CANDIDATE_ID_INVALID")],
)
def test_candidate_validation(direct_deploy, direct_vm, ids, error):
    contract = deploy_case(direct_deploy)
    with direct_vm.expect_revert(error):
        contract.assess(CASE_ID, PROPOSAL, ids)
    assert contract.read_overlap_status(CASE_ID) == "UNASSESSED"


@pytest.mark.parametrize(
    "decision,relation,status",
    [
        ({}, "DISTINCT", "CLEAR"),
        ({"objective": True}, "COMPLEMENTARY", "CLEAR"),
        (
            {"objective": True, "deliverable": True, "work_package": True},
            "MATERIAL_OVERLAP",
            "REVIEW_REQUIRED",
        ),
        ({"sufficient": False}, "INSUFFICIENT_EVIDENCE", "INCOMPLETE"),
    ],
)
def test_relation_and_status_derivation(
    direct_deploy, direct_vm, decision, relation, status
):
    contract = deploy_case(direct_deploy)
    mock_assessment(direct_vm, **decision)
    contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])

    assert contract.read_overlap_status(CASE_ID) == status
    assert int(contract.get_latest_revision(CASE_ID)) == 1
    assessment = contract.get_assessment(CASE_ID, 1)
    finding = contract.get_candidate_finding(CASE_ID, 1, 0)
    assert assessment.overall_status == status
    assert int(assessment.candidate_count) == 1
    assert len(assessment.evidence_digest) == 64
    assert len(assessment.assessment_input_digest) == 64
    assert int(finding.appl_id) == APPL_ID_A
    assert finding.relation == relation


def test_insufficient_evidence_dominates_material_candidate(direct_deploy, direct_vm):
    contract = deploy_case(direct_deploy)
    ids = (APPL_ID_A, APPL_ID_B)
    leader = {
        "findings": [
            {
                "appl_id": APPL_ID_A,
                "evidence_sufficient": True,
                "same_objective": True,
                "same_deliverable": True,
                "same_work_package": True,
            },
            {
                "appl_id": APPL_ID_B,
                "evidence_sufficient": False,
                "same_objective": False,
                "same_deliverable": False,
                "same_work_package": False,
            },
        ]
    }
    mock_reporter(direct_vm, {"status": 200, "body": api_body(ids)})
    direct_vm.mock_llm(PROMPT_PATTERN, json.dumps(leader))
    contract.assess(CASE_ID, PROPOSAL, list(reversed(ids)))
    assert contract.read_overlap_status(CASE_ID) == "INCOMPLETE"
    assert int(contract.get_candidate_finding(CASE_ID, 1, 0).appl_id) == APPL_ID_A
    assert int(contract.get_candidate_finding(CASE_ID, 1, 1).appl_id) == APPL_ID_B


@pytest.mark.parametrize(
    "response,error",
    [
        ({"status": 503, "body": "{}"}, "REPORTER_UNAVAILABLE"),
        ({"status": 200, "body": "not-json"}, "REPORTER_RESPONSE_INVALID"),
        ({"status": 200, "body": json.dumps({"results": []})}, "REPORTER_IDENTITY_MISMATCH"),
        (
            {"status": 200, "body": api_body((APPL_ID_B,))},
            "REPORTER_IDENTITY_MISMATCH",
        ),
    ],
)
def test_reporter_failures_do_not_write(direct_deploy, direct_vm, response, error):
    contract = deploy_case(direct_deploy)
    mock_reporter(direct_vm, response)
    with direct_vm.expect_revert(error):
        contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])
    assert contract.read_overlap_status(CASE_ID) == "UNASSESSED"
    assert int(contract.get_latest_revision(CASE_ID)) == 0


@pytest.mark.parametrize(
    "bad_output,error",
    [
        ({"wrong": []}, "LLM_OUTPUT_INVALID"),
        (
            {
                "findings": [
                    {
                        "appl_id": APPL_ID_A,
                        "evidence_sufficient": False,
                        "same_objective": True,
                        "same_deliverable": False,
                        "same_work_package": False,
                    }
                ]
            },
            "LLM_INVARIANT_INVALID",
        ),
        (
            {
                "findings": [
                    {
                        "appl_id": APPL_ID_A,
                        "evidence_sufficient": True,
                        "same_objective": True,
                        "same_deliverable": False,
                        "same_work_package": True,
                    }
                ]
            },
            "LLM_INVARIANT_INVALID",
        ),
    ],
)
def test_llm_failures_do_not_write(direct_deploy, direct_vm, bad_output, error):
    contract = deploy_case(direct_deploy)
    mock_reporter(direct_vm, {"status": 200, "body": api_body()})
    direct_vm.mock_llm(PROMPT_PATTERN, json.dumps(bad_output))
    with direct_vm.expect_revert(error):
        contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])
    assert contract.read_overlap_status(CASE_ID) == "UNASSESSED"


@pytest.mark.parametrize(
    "changed_field",
    ["evidence_sufficient", "same_objective", "same_deliverable", "same_work_package"],
)
def test_validator_binds_every_consequential_field(
    direct_deploy, direct_vm, changed_field
):
    contract = deploy_case(direct_deploy)
    leader = {
        "sufficient": True,
        "objective": changed_field == "same_work_package",
        "deliverable": changed_field == "same_work_package",
        "work_package": changed_field == "same_work_package",
    }
    mock_assessment(direct_vm, **leader)
    contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])

    direct_vm.clear_mocks()
    mock_reporter(direct_vm, {"status": 200, "body": api_body()})
    changed = {
        "evidence_sufficient": leader["sufficient"],
        "same_objective": leader["objective"],
        "same_deliverable": leader["deliverable"],
        "same_work_package": leader["work_package"],
    }
    changed[changed_field] = not changed[changed_field]
    direct_vm.mock_llm(
        PROMPT_PATTERN,
        llm_body(
            sufficient=changed["evidence_sufficient"],
            objective=changed["same_objective"],
            deliverable=changed["same_deliverable"],
            work_package=changed["same_work_package"],
        ),
    )
    assert direct_vm.run_validator() is False


@pytest.mark.parametrize(
    "changed_field",
    ["evidence_sufficient", "same_objective", "same_deliverable", "same_work_package"],
)
def test_validator_disagreement_rolls_back_transaction(
    direct_deploy, direct_vm, monkeypatch, changed_field
):
    contract = deploy_case(direct_deploy)
    contract_instance = object.__getattribute__(contract, "_instance")
    gl_vm = contract_instance.assess.__globals__["gl"].vm
    leader = {
        "sufficient": True,
        "objective": changed_field == "same_work_package",
        "deliverable": changed_field == "same_work_package",
        "work_package": changed_field == "same_work_package",
    }
    mock_assessment(direct_vm, **leader)

    def reject_disagreement(leader_fn, validator_fn):
        leader_result = leader_fn()
        direct_vm.clear_mocks()
        mock_reporter(direct_vm, {"status": 200, "body": api_body()})
        changed = dict(leader)
        key = {
            "evidence_sufficient": "sufficient",
            "same_objective": "objective",
            "same_deliverable": "deliverable",
            "same_work_package": "work_package",
        }[changed_field]
        changed[key] = not changed[key]
        direct_vm.mock_llm(PROMPT_PATTERN, llm_body(**changed))
        if not validator_fn(gl_vm.Return(calldata=leader_result)):
            raise RuntimeError("validator disagreement")
        return leader_result

    monkeypatch.setattr(gl_vm, "run_nondet_unsafe", reject_disagreement)
    before = contract.get_case(CASE_ID)
    with pytest.raises(RuntimeError, match="validator disagreement"):
        contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])

    assert contract.get_case(CASE_ID) == before
    assert contract.read_overlap_status(CASE_ID) == "UNASSESSED"
    with direct_vm.expect_revert("ASSESSMENT_NOT_FOUND"):
        contract.get_assessment(CASE_ID, 1)


def test_validator_agrees_on_identical_decision(direct_deploy, direct_vm):
    contract = deploy_case(direct_deploy)
    mock_assessment(direct_vm, objective=True)
    contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])
    assert direct_vm.run_validator() is True


def test_validator_rejects_changed_source_digest(direct_deploy, direct_vm):
    contract = deploy_case(direct_deploy)
    mock_assessment(direct_vm)
    contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])

    direct_vm.clear_mocks()
    changed = json.loads(api_body())
    changed["results"][0]["abstract_text"] += " Source changed."
    mock_reporter(direct_vm, {"status": 200, "body": json.dumps(changed)})
    direct_vm.mock_llm(PROMPT_PATTERN, llm_body())
    assert direct_vm.run_validator() is False


def test_nondeterministic_closures_capture_only_picklable_primitives(
    direct_deploy, direct_vm
):
    import inspect
    import pickle

    contract = deploy_case(direct_deploy)
    mock_assessment(direct_vm)
    contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])
    _, leader_fn, validator_fn = direct_vm._captured_validators[-1]
    for function in (leader_fn, validator_fn):
        for value in inspect.getclosurevars(function).nonlocals.values():
            pickle.dumps(value)


def test_reassessment_preserves_history(direct_deploy, direct_vm):
    contract = deploy_case(direct_deploy)
    mock_assessment(direct_vm)
    contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])
    first = contract.get_assessment(CASE_ID, 1)

    direct_vm.clear_mocks()
    mock_assessment(
        direct_vm,
        objective=True,
        deliverable=True,
        work_package=True,
    )
    contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])

    assert int(contract.get_latest_revision(CASE_ID)) == 2
    assert contract.get_assessment(CASE_ID, 1) == first
    assert contract.get_assessment(CASE_ID, 2).overall_status == "REVIEW_REQUIRED"


def test_view_bounds(direct_deploy, direct_vm):
    contract = deploy_case(direct_deploy)
    with direct_vm.expect_revert("ASSESSMENT_NOT_FOUND"):
        contract.get_assessment(CASE_ID, 1)
    mock_assessment(direct_vm)
    contract.assess(CASE_ID, PROPOSAL, [APPL_ID_A])
    with direct_vm.expect_revert("FINDING_NOT_FOUND"):
        contract.get_candidate_finding(CASE_ID, 1, 1)


def test_unauthorized_upgrade_rejected(direct_deploy, direct_vm, direct_bob):
    contract = direct_deploy(CONTRACT)
    with direct_vm.prank(direct_bob):
        with direct_vm.expect_revert("UNAUTHORIZED"):
            contract.upgrade(b"replacement")


def test_administrator_upgrade_path_preserves_storage(direct_deploy):
    contract = deploy_case(direct_deploy)
    before = contract.get_case(CASE_ID)
    contract.upgrade(b"replacement")
    assert contract.get_case(CASE_ID) == before
