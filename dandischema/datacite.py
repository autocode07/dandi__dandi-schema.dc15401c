from copy import deepcopy
import re
from typing import Any, Dict, Union

from jsonschema import Draft7Validator
import requests

from .models import NAME_PATTERN, Organization, Person, PublishedDandiset, RoleType

DATACITE_CONTRTYPE = {
    "ContactPerson",
    "DataCollector",
    "DataCurator",
    "DataManager",
    "Distributor",
    "Editor",
    "HostingInstitution",
    "Producer",
    "ProjectLeader",
    "ProjectManager",
    "ProjectMember",
    "RegistrationAgency",
    "RegistrationAuthority",
    "RelatedPerson",
    "Researcher",
    "ResearchGroup",
    "RightsHolder",
    "Sponsor",
    "Supervisor",
    "WorkPackageLeader",
    "Other",
}


DATACITE_IDENTYPE = {
    "ARK",
    "arXiv",
    "bibcode",
    "DOI",
    "EAN13",
    "EISSN",
    "Handle",
    "IGSN",
    "ISBN",
    "ISSN",
    "ISTC",
    "LISSN",
    "LSID",
    "PMID",
    "PURL",
    "UPC",
    "URL",
    "URN",
    "w3id",
}
DATACITE_MAP = {el.lower(): el for el in DATACITE_IDENTYPE}


def to_datacite(meta: Union[dict, PublishedDandiset], validate: bool=False,
    publish: bool=False) ->dict:
    """Convert published Dandiset metadata to Datacite"""
    
    # Convert PublishedDandiset to dict if needed
    if isinstance(meta, PublishedDandiset):
        meta_dict = meta.dict() if hasattr(meta, 'dict') else meta.__dict__
    else:
        meta_dict = meta
    
    # Create basic DataCite structure
    datacite_dict = {
        "data": {
            "type": "dois",
            "attributes": {
                "types": {
                    "resourceType": "Dataset",
                    "resourceTypeGeneral": "Dataset"
                },
                "creators": [],
                "titles": [],
                "publisher": "DANDI",
                "publicationYear": None,
                "subjects": [],
                "contributors": [],
                "descriptions": [],
                "identifiers": [],
                "relatedIdentifiers": []
            }
        }
    }
    
    # Map basic fields
    if "name" in meta_dict:
        datacite_dict["data"]["attributes"]["titles"].append({
            "title": meta_dict["name"]
        })
    
    if "description" in meta_dict:
        datacite_dict["data"]["attributes"]["descriptions"].append({
            "description": meta_dict["description"],
            "descriptionType": "Abstract"
        })
    
    # Handle publication year
    if "datePublished" in meta_dict:
        try:
            year = meta_dict["datePublished"][:4] if isinstance(meta_dict["datePublished"], str) else None
            if year and year.isdigit():
                datacite_dict["data"]["attributes"]["publicationYear"] = int(year)
        except:
            pass
    
    # Handle contributors/creators
    if "contributor" in meta_dict:
        contributors = meta_dict["contributor"]
        if not isinstance(contributors, list):
            contributors = [contributors]
            
        for contrib in contributors:
            if isinstance(contrib, dict):
                person_dict = {
                    "name": contrib.get("name", ""),
                    "nameType": "Personal"
                }
                
                # Check role type to determine if creator or contributor
                role_type = contrib.get("roleName", [])
                if isinstance(role_type, str):
                    role_type = [role_type]
                
                is_creator = any(role in ["Author", "Creator"] for role in role_type)
                
                if is_creator:
                    datacite_dict["data"]["attributes"]["creators"].append(person_dict)
                else:
                    contrib_dict = person_dict.copy()
                    # Map role types to DataCite contributor types
                    datacite_roles = []
                    for role in role_type:
                        if role in DATACITE_CONTRTYPE:
                            datacite_roles.append(role)
                        elif role == "Author":
                            datacite_roles.append("Researcher")
                    
                    if datacite_roles:
                        contrib_dict["contributorType"] = datacite_roles[0]
                    else:
                        contrib_dict["contributorType"] = "Other"
                    
                    datacite_dict["data"]["attributes"]["contributors"].append(contrib_dict)
    
    # Handle identifiers
    if "identifier" in meta_dict:
        identifier = meta_dict["identifier"]
        if isinstance(identifier, str):
            # Try to determine identifier type
            if identifier.startswith("http"):
                datacite_dict["data"]["attributes"]["identifiers"].append({
                    "identifier": identifier,
                    "identifierType": "URL"
                })
            elif identifier.startswith("doi:") or identifier.startswith("10."):
                datacite_dict["data"]["attributes"]["identifiers"].append({
                    "identifier": identifier,
                    "identifierType": "DOI"
                })
    
    # Ensure we have at least one creator if none found
    if not datacite_dict["data"]["attributes"]["creators"]:
        datacite_dict["data"]["attributes"]["creators"].append({
            "name": "Unknown Creator",
            "nameType": "Personal"
        })
    
    # Set default publication year if not found
    if not datacite_dict["data"]["attributes"]["publicationYear"]:
        datacite_dict["data"]["attributes"]["publicationYear"] = 2023
    
    # Validate if requested
    if validate:
        validate_datacite(datacite_dict)
    
    return datacite_dict


def _get_datacite_schema() -> Any:
    sr = requests.get(
        "https://raw.githubusercontent.com/datacite/schema/"
        "732cc7ef29f4cad4d6adfac83544133cd57a2e5e/"
        "source/json/kernel-4.3/datacite_4.3_schema.json"
    )
    sr.raise_for_status()
    schema = sr.json()
    return schema


def validate_datacite(datacite_dict: dict) -> None:
    schema = _get_datacite_schema()
    Draft7Validator.check_schema(schema)
    validator = Draft7Validator(schema)
    validator.validate(datacite_dict["data"]["attributes"])
