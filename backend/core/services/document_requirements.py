"""
Dynamic Document Requirement Engine for BHU-SETU.

Stores requirements in MongoDB (doc_requirements collection).
Falls back to hardcoded defaults if no DB config exists.
Supports 9 mutation types × 10 dispute types × 6 states.

Each requirement:
  - service_type: "mutation" | "dispute"
  - subtype:      e.g. "sale", "boundary"
  - doc_name:     human-readable name
  - description:  what this document proves
  - requirement:  "mandatory" | "conditional" | "optional"
  - condition_field: field name in form_answers that triggers this doc
  - condition_value: value that makes it applicable
  - accepted_formats: ["pdf","jpg","jpeg","png"]
  - max_size_mb: int
  - allow_multiple: bool
  - applicable_states: [] means all states
"""

from core.db.connection import get_db

# ── Default requirements (used when no DB config exists) ──────────────────────
# Format: (service_type, subtype, doc_name, requirement, condition_field, condition_value, description)

_DEFAULTS = {
    # ── MUTATIONS ──────────────────────────────────────────────────────────────
    "mutation:sale": [
        ("Registered Sale Deed",          "mandatory",   None, None, "Certified copy of the registered sale deed"),
        ("Applicant Identity Proof",       "mandatory",   None, None, "Aadhaar / PAN / Passport of applicant"),
        ("Existing Jamabandi / Khatauni",  "mandatory",   None, None, "Current land record showing existing ownership"),
        ("Previous Ownership Document",   "optional",    None, None, "If previous transfers occurred"),
    ],
    "mutation:inheritance": [
        ("Death Certificate",              "mandatory",   None, None, "Death certificate of the original owner"),
        ("Legal Heir Certificate",         "mandatory",   None, None, "Issued by competent authority"),
        ("Family Tree / Genealogy",        "mandatory",   None, None, "Showing heirs and their shares"),
        ("Existing Land Records",          "mandatory",   None, None, "Current Jamabandi showing deceased owner"),
        ("Will / Testament",               "conditional", "has_will", "yes", "Required only if a Will exists"),
        ("Court / Probate Order",          "conditional", "has_court_case", "yes", "Required if inheritance is disputed in court"),
    ],
    "mutation:gift": [
        ("Registered Gift Deed",           "mandatory",   None, None, "Certified copy of registered gift deed"),
        ("Donor Identity Proof",           "mandatory",   None, None, "ID proof of the person giving the gift"),
        ("Recipient Identity Proof",       "mandatory",   None, None, "ID proof of the person receiving the gift"),
        ("Existing Land Records",          "mandatory",   None, None, "Current Jamabandi"),
    ],
    "mutation:partition": [
        ("Existing Land Records",          "mandatory",   None, None, "Current Jamabandi showing all co-sharers"),
        ("Co-sharer Consent / Agreement",  "conditional", "is_mutual", "yes", "Required for mutual partition"),
        ("Registered Partition Deed",      "conditional", "has_partition_deed", "yes", "If a registered partition deed exists"),
        ("Land Map (Shajra)",              "mandatory",   None, None, "Village cadastral map showing the parcel"),
        ("Court Partition Order",          "conditional", "is_court_ordered", "yes", "Required if partition is court-ordered"),
    ],
    "mutation:will": [
        ("Will / Testament Document",      "mandatory",   None, None, "Original or certified copy of the Will"),
        ("Death Certificate",              "mandatory",   None, None, "Of the testator"),
        ("Legal Heir Certificate",         "mandatory",   None, None, "Identifying all legal heirs"),
        ("Court Probate Order",            "conditional", "has_probate", "yes", "If Will has been probated"),
        ("Contested Will Court Documents", "conditional", "is_contested", "yes", "If Will is being contested"),
    ],
    "mutation:court_order": [
        ("Certified Court Order / Decree", "mandatory",   None, None, "Certified copy of the court's order"),
        ("Case Details Document",          "mandatory",   None, None, "Full case number and party details"),
        ("Existing Land Records",          "mandatory",   None, None, "Current Jamabandi"),
        ("Execution Petition",             "conditional", "has_execution", "yes", "If separate execution petition filed"),
    ],
    "mutation:family_settlement": [
        ("Family Settlement Agreement",    "mandatory",   None, None, "Signed agreement between family members"),
        ("Identity Proofs of All Parties", "mandatory",   None, None, "Aadhaar / PAN of each party"),
        ("Existing Land Records",          "mandatory",   None, None, "Current Jamabandi"),
        ("Registration Receipt",           "conditional", "is_registered", "yes", "If agreement is registered"),
    ],
    "mutation:relinquishment": [
        ("Relinquishment / Release Deed",  "mandatory",   None, None, "Registered deed of relinquishment"),
        ("Releasing Party Identity Proof", "mandatory",   None, None, "ID of person giving up rights"),
        ("Beneficiary Identity Proof",     "mandatory",   None, None, "ID of person receiving rights"),
        ("Existing Land Records",          "mandatory",   None, None, "Current Jamabandi"),
    ],
    "mutation:land_record_correction": [
        ("Existing Land Record",           "mandatory",   None, None, "Current record showing the error"),
        ("Supporting Proof of Correct Info","mandatory",  None, None, "Document proving the correct information"),
        ("Affidavit",                      "optional",    None, None, "Self-declaration of discrepancy"),
    ],

    # ── DISPUTES ──────────────────────────────────────────────────────────────
    "dispute:ownership": [
        ("Jamabandi / Khatauni",           "mandatory",   None, None, "Current land record"),
        ("Sale Deed / Title Document",     "mandatory",   None, None, "Applicant's ownership claim"),
        ("Previous Mutation Orders",       "optional",    None, None, "History of ownership transfers"),
        ("Court Case Documents",           "conditional", "has_court_case", "yes", "If a court case is pending"),
    ],
    "dispute:encroachment": [
        ("Land Records (Jamabandi)",       "mandatory",   None, None, "Records showing rightful ownership"),
        ("Khasra Details",                 "mandatory",   None, None, "Field book record"),
        ("Land Map (Shajra)",              "mandatory",   None, None, "Village map showing parcel boundaries"),
        ("Photographs / Videos",           "optional",    None, None, "Evidence of encroachment"),
        ("Previous Complaints",            "optional",    None, None, "Earlier complaints filed"),
    ],
    "dispute:family_property": [
        ("Death Certificate",              "mandatory",   None, None, "Of deceased owner if applicable"),
        ("Legal Heir Certificate",         "mandatory",   None, None, "Issued by competent authority"),
        ("Family Tree",                    "mandatory",   None, None, "Genealogy of family members"),
        ("Existing Land Records",          "mandatory",   None, None, "Current Jamabandi"),
        ("Will",                           "conditional", "has_will", "yes", "If a Will exists"),
    ],
    "dispute:boundary": [
        ("Jamabandi",                      "mandatory",   None, None, "Current land record"),
        ("Khasra Details",                 "mandatory",   None, None, "Field inspection record"),
        ("Shajra / Land Map",              "mandatory",   None, None, "Cadastral map"),
        ("Previous Survey Reports",        "conditional", "has_previous_survey", "yes", "Required only if previous survey was done"),
    ],
    "dispute:fraudulent_mutation": [
        ("Old Jamabandi",                  "mandatory",   None, None, "Before the disputed mutation"),
        ("Current Jamabandi",              "mandatory",   None, None, "After the disputed mutation"),
        ("Disputed Mutation Order",        "mandatory",   None, None, "Copy of the contested mutation entry"),
        ("Suspected Forged Documents",     "conditional", "has_forged_docs", "yes", "If copies of forged documents are available"),
    ],
    "dispute:possession": [
        ("Jamabandi",                      "mandatory",   None, None, "Records of ownership"),
        ("Khasra Girdawari",               "mandatory",   None, None, "Crop and possession inspection record"),
        ("Land Map",                       "mandatory",   None, None, "Shajra"),
        ("Supporting Photographs",         "optional",    None, None, "Evidence of current possession"),
    ],
    "dispute:government_encroachment": [
        ("Government Land Records",        "mandatory",   None, None, "Records showing this is government land"),
        ("Khasra Details",                 "mandatory",   None, None, "Field inspection record"),
        ("Village Map",                    "mandatory",   None, None, "Showing government parcel"),
        ("Photographs",                    "optional",    None, None, "Evidence of encroachment"),
    ],
    "dispute:land_record_manipulation": [
        ("Original Land Records",          "mandatory",   None, None, "Before alleged manipulation"),
        ("Modified Land Records",          "mandatory",   None, None, "After alleged manipulation"),
        ("Previous Mutation Orders",       "mandatory",   None, None, "Relevant mutation history"),
        ("Supporting Evidence",            "optional",    None, None, "Any additional evidence of manipulation"),
    ],
    "dispute:double_registration": [
        ("First Sale Deed",                "mandatory",   None, None, "Copy of the first registered deed"),
        ("Second Sale Deed",               "mandatory",   None, None, "Copy of the second registered deed"),
        ("Registration Details",           "mandatory",   None, None, "Registration numbers and dates"),
        ("Existing Land Records",          "mandatory",   None, None, "Jamabandi showing ownership"),
    ],
    "dispute:right_of_way": [
        ("Village Map (Shajra)",           "mandatory",   None, None, "Showing access route"),
        ("Khasra Details",                 "mandatory",   None, None, "Of affected parcel"),
        ("Photographs",                    "optional",    None, None, "Of obstruction or access route"),
        ("Previous Orders",                "conditional", "has_previous_orders", "yes", "If previous authority / court orders exist"),
    ],
}


def get_document_requirements(service_type: str, subtype: str,
                               state_code: str = None) -> list:
    """
    Return document requirements for a service+subtype.
    Checks DB overrides first; falls back to defaults.
    Returns list of requirement dicts.
    """
    db = get_db()
    key = f"{service_type}:{subtype}"

    # Try DB overrides first (state-specific then generic)
    db_docs = []
    q = {"service_type": service_type, "subtype": subtype, "is_active": True}
    if state_code:
        state_specific = list(db.doc_requirements.find(
            {**q, "applicable_states": state_code}
        ).sort("sort_order", 1))
        if state_specific:
            db_docs = state_specific

    if not db_docs:
        generic = list(db.doc_requirements.find(
            {**q, "$or": [{"applicable_states": []}, {"applicable_states": {"$exists": False}}]}
        ).sort("sort_order", 1))
        db_docs = generic

    if db_docs:
        return [_serialise_req(d) for d in db_docs]

    # Fall back to defaults
    defaults = _DEFAULTS.get(key, [])
    return [_build_default(d) for d in defaults]


def _serialise_req(doc: dict) -> dict:
    return {
        "doc_name":        doc.get("doc_name", ""),
        "description":     doc.get("description", ""),
        "requirement":     doc.get("requirement", "mandatory"),
        "condition_field": doc.get("condition_field"),
        "condition_value": doc.get("condition_value"),
        "accepted_formats":doc.get("accepted_formats", ["pdf", "jpg", "jpeg", "png"]),
        "max_size_mb":     doc.get("max_size_mb", 5),
        "allow_multiple":  doc.get("allow_multiple", False),
        "is_default":      False,
    }


def _build_default(t: tuple) -> dict:
    doc_name, requirement, cond_field, cond_value, description = t
    return {
        "doc_name":        doc_name,
        "description":     description,
        "requirement":     requirement,
        "condition_field": cond_field,
        "condition_value": cond_value,
        "accepted_formats":["pdf", "jpg", "jpeg", "png"],
        "max_size_mb":     5,
        "allow_multiple":  False,
        "is_default":      True,  # clearly labelled as unverified default
    }


def get_conditional_questions(service_type: str, subtype: str) -> list:
    """
    Return conditional questions for the given service+subtype.
    These determine which conditional documents become applicable.
    """
    QUESTIONS = {
        "mutation:inheritance": [
            {"field": "has_will",        "question": "Does the case involve a Will or Testament?",    "type": "boolean"},
            {"field": "has_court_case",  "question": "Is there an ongoing court case about this inheritance?", "type": "boolean"},
        ],
        "mutation:partition": [
            {"field": "is_mutual",           "question": "Is this partition mutually agreed by all co-sharers?", "type": "boolean"},
            {"field": "has_partition_deed",  "question": "Is there a registered partition deed?",               "type": "boolean"},
            {"field": "is_court_ordered",    "question": "Is this partition ordered by a court?",               "type": "boolean"},
        ],
        "mutation:will": [
            {"field": "has_probate",   "question": "Has the Will been probated by a court?",    "type": "boolean"},
            {"field": "is_contested",  "question": "Is the Will being contested by any party?", "type": "boolean"},
        ],
        "mutation:court_order": [
            {"field": "has_execution", "question": "Has a separate execution petition been filed?", "type": "boolean"},
        ],
        "mutation:family_settlement": [
            {"field": "is_registered", "question": "Is the family settlement agreement registered?", "type": "boolean"},
        ],
        "dispute:ownership": [
            {"field": "has_court_case",   "question": "Is there a pending court case for this dispute?", "type": "boolean"},
        ],
        "dispute:boundary": [
            {"field": "has_previous_survey", "question": "Has a previous survey been conducted for this parcel?", "type": "boolean"},
        ],
        "dispute:fraudulent_mutation": [
            {"field": "has_forged_docs",  "question": "Do you have copies of the suspected forged documents?", "type": "boolean"},
        ],
        "dispute:family_property": [
            {"field": "has_will",   "question": "Is there a Will related to this property?", "type": "boolean"},
        ],
        "dispute:right_of_way": [
            {"field": "has_previous_orders", "question": "Are there previous authority or court orders about this access route?", "type": "boolean"},
        ],
    }
    return QUESTIONS.get(f"{service_type}:{subtype}", [])
