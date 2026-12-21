# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 NYU.
#
# ultraviolet is free software; you can redistribute it and/or modify it
# under the terms of the MIT License; see LICENSE file for more details.
"""Tests for pre-filling Journal fields from a Journal community."""

import json
import re

import pytest
from flask import current_app, url_for
from invenio_access.permissions import authenticated_user
from invenio_access.utils import get_identity
from invenio_accounts.testutils import login_user_via_session
from invenio_communities import current_communities
from invenio_communities.communities.records.api import Community
from invenio_records_resources.services.custom_fields.mappings import Mapping
from invenio_search import current_search_client
from invenio_search.engine import dsl
from invenio_search.utils import build_alias_name
from invenio_vocabularies.proxies import current_service as vocabulary_service
from invenio_vocabularies.records.api import Vocabulary


@pytest.fixture()
def community_types(superuser_identity):
    """Create the community types vocabulary."""
    vocabulary_service.create_type(superuser_identity, "communitytypes", "comtyp")
    for type_id, title in [("journal", "Journal"), ("topic", "Topic")]:
        vocabulary_service.create(
            superuser_identity,
            {"id": type_id, "title": {"en": title}, "type": "communitytypes"},
        )
    Vocabulary.index.refresh()


@pytest.fixture()
def communities_custom_fields(services):
    """Add the community custom fields to the search mapping.

    Same as ``invenio communities custom-fields init``.
    """
    properties = Mapping.properties_for_fields(
        None,
        current_app.config["COMMUNITIES_CUSTOM_FIELDS"],
    )
    dsl.Index(
        build_alias_name(Community.index._name),
        using=current_search_client,
    ).put_mapping(body={"properties": properties})


@pytest.fixture()
def create_community(
    running_app,
    community_types,
    communities_custom_fields,
    admin_user,
):
    """Factory creating a community owned by the admin user."""
    identity = get_identity(admin_user)
    identity.provides.add(authenticated_user)

    def _create(slug, title, type_id, custom_fields=None):
        community = current_communities.service.create(
            identity,
            {
                "access": {"visibility": "public", "record_policy": "open"},
                "slug": slug,
                "metadata": {"title": title, "type": {"id": type_id}},
                "custom_fields": custom_fields or {},
            },
        )
        current_communities.service.indexer.refresh()
        return community

    return _create


def _deposit_form_custom_fields(client, user, community=None):
    """Open the deposit form and return the new record's custom fields."""
    login_user_via_session(client, email=user.email)
    params = {"community": community} if community else {}
    url = url_for("invenio_app_rdm_records.deposit_create", _external=True, **params)
    response = client.get(url)
    assert response.status_code == 200
    match = re.search(
        r'name="deposits-record"\s+value=\'([^\']*)\'',
        response.data.decode(),
    )
    return json.loads(match.group(1))["custom_fields"]


def test_journal_community_prefills_title_and_issn(
    client,
    admin_user,
    create_community,
):
    create_community("slug", "Journal Title", "journal", {"uv:issn": "2049-3630"})

    custom_fields = _deposit_form_custom_fields(client, admin_user, "slug")

    assert custom_fields == {
        "journal:journal": {"title": "Journal Title", "issn": "2049-3630"},
    }


def test_journal_community_without_issn_prefills_title(
    client,
    admin_user,
    create_community,
):
    create_community("slug", "Journal Title", "journal")

    custom_fields = _deposit_form_custom_fields(client, admin_user, "slug")

    assert custom_fields == {"journal:journal": {"title": "Journal Title"}}


def test_non_journal_community_does_not_prefill(client, admin_user, create_community):
    create_community("slug", "Journal Title", "topic", {"uv:issn": "2049-3630"})

    custom_fields = _deposit_form_custom_fields(client, admin_user, "slug")

    assert custom_fields == {}


def test_no_community_does_not_prefill(services, client, admin_user):
    custom_fields = _deposit_form_custom_fields(client, admin_user)

    assert custom_fields == {}
