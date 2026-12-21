"""Helpers for the deposit form."""

from flask import g, request
from invenio_communities.proxies import current_communities


def default_custom_fields():
    """Default custom fields for a new upload."""
    community_id = request.args.get("community")
    if not community_id:
        return {}

    community = current_communities.service.read(
        id_=community_id,
        identity=g.identity,
    ).to_dict()

    metadata = community.get("metadata", {})
    if metadata.get("type", {}).get("id") != "journal":
        return {}

    journal = {"title": metadata.get("title", "")}

    issn = community.get("custom_fields", {}).get("uv:issn")
    if issn:
        journal["issn"] = issn

    return {"journal:journal": journal}
