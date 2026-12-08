from copy import deepcopy
import json
from pathlib import Path

import pytest

import nhs_notify_letters_onboarding as onboarding

CANONICAL_ADDRESS_URL = (
    "https://fhir.nhs.uk/StructureDefinition/Extension-England-recipient-address"
)
VALID_DOCUMENT_REFERENCE = {
    "resourceType": "DocumentReference",
    "id": "82bfb7f3-4889-4e15-b308-bbe4e3cd431f",
    "status": "current",
    "docStatus": "final",
    "type": {
        "coding": [
            {
                "system": "http://snomed.info/sct",
                "code": "749001000000101",
                "display": "Appointment",
            }
        ]
    },
    "subject": {
        "identifier": {
            "system": "https://fhir.nhs.uk/Id/nhs-number",
            "value": "9876543210",
        },
        "extension": [
            {
                "url": CANONICAL_ADDRESS_URL,
                "valueAddress": {
                    "line": ["1 Some Street", "Someville", "Someshire"],
                    "postalCode": "SS1 2SS",
                },
            }
        ],
    },
    "author": [
        {
            "identifier": {
                "system": "https://fhir.nhs.uk/Id/ods-organization-code",
                "value": "RX809",
            },
            "display": "Example NHS Trust",
        }
    ],
    "custodian": {
        "identifier": {
            "system": "https://fhir.nhs.uk/Id/ods-organization-code",
            "value": "C4L8E",
        },
        "display": "NHS ENGLAND: NHS NOTIFY",
    },
    "date": "2025-11-19T14:30:00Z",
    "description": "Appointment notification letter for outpatient consultation",
    "content": [
        {
            "attachment": {
                "contentType": "application/pdf",
                "title": "Appointment Letter - November 2025",
                "data": "JVBERi0xLjc=",
            }
        }
    ],
}


class TestValidation:
    def test_published_example_is_valid(self):
        example = Path(__file__).resolve().parents[3] / "example.json"
        onboarding.validate(json.loads(example.read_text(encoding="utf-8")))

    @pytest.mark.parametrize(
        ("code", "display"),
        [
            ("749001000000101", "Appointment"),
            # Live trust regression: retain the legacy SNOMED code.
            ("308540004", "Appointment"),
            ("823681000000100", "Outpatient appointment letter"),
            ("371530004", "Clinical consultation report"),
        ],
    )
    def test_accepts_snomed_coding(self, code, display):
        document = deepcopy(VALID_DOCUMENT_REFERENCE)
        document["type"]["coding"][0].update(code=code, display=display)

        onboarding.validate(document)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("system", "https://example.org/other-system"),
            ("system", None),
            ("code", None),
            ("code", 749001000000101),
            ("code", " \t"),
            ("display", None),
            ("display", 1),
            ("display", ""),
        ],
    )
    def test_rejects_malformed_snomed_coding(self, field, value):
        document = deepcopy(VALID_DOCUMENT_REFERENCE)
        coding = document["type"]["coding"][0]
        if value is None:
            del coding[field]
        else:
            coding[field] = value

        with pytest.raises(onboarding.ValidationError) as error:
            onboarding.validate(document)

        expected_path = ["type", "coding", 0]
        if value is not None:
            expected_path.append(field)
        assert list(error.value.absolute_path) == expected_path

    def test_accepts_multiple_addresses(self):
        document = deepcopy(VALID_DOCUMENT_REFERENCE)
        extension = document["subject"]["extension"]
        extension.append(deepcopy(extension[0]))

        onboarding.validate(document)

    @pytest.mark.parametrize(
        "url",
        [
            "https://example.org/address",
            "https://notify.nhs.uk/fhir/StructureDefinition/recipient-address",
        ],
    )
    def test_rejects_other_extension_urls(self, url):
        document = deepcopy(VALID_DOCUMENT_REFERENCE)
        document["subject"]["extension"][0]["url"] = url

        with pytest.raises(onboarding.ValidationError) as error:
            onboarding.validate(document)

        assert list(error.value.absolute_path) == ["subject", "extension", 0, "url"]

    def test_rejects_another_custodian_without_restricting_author(self):
        document = deepcopy(VALID_DOCUMENT_REFERENCE)
        document["author"][0]["identifier"]["value"] = "RX810"
        onboarding.validate(document)

        document["custodian"]["identifier"]["value"] = "RX810"
        with pytest.raises(onboarding.ValidationError) as error:
            onboarding.validate(document)

        assert error.value.validator == "const"
        assert list(error.value.absolute_path) == ["custodian", "identifier", "value"]

    def test_raises_validation_error_when_required_field_missing(self):
        invalid = {**VALID_DOCUMENT_REFERENCE}
        del invalid["subject"]

        with pytest.raises(onboarding.ValidationError):
            onboarding.validate(invalid)
