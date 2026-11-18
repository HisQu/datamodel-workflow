"""A fictional installation for the permissions pages (groups as permission sets, accounts.md
GS-1 to GS-7; the redesign's screens R3-3), staged through the real HTTP API of a running DMW
stack, for `just sandbox walk` (S7) and the critique rounds' screenshots.

    python -m tests.e2e.permissions_world --sandbox-stage

reads `SANDBOX_ORIGIN` (the web origin; the API is at `<origin>/api`), `SANDBOX_SETUP_TOKEN`
and `SANDBOX_SEED_OUT`, and writes `accounts.json` (the personas a walk signs in as) and
`pages.json` (the pages by name, ids and invitation tokens filled in) there. It reads no mail
and needs nothing in the server's process: where the server sends no mail, an administrator's
invitation is active at once (PP-D2), and a sign-up waits for an administrator. Fictional
people, groups and projects only.

Join links into the register's Readers (#192.2), made by its lead: `join-link` admits two
people, for the walk's two joiners to use up; `join-link-used-up` was used up by a third;
`join-link-revoked` was revoked. An expired link cannot be staged: a link holds an hour at
least, and the server's clock is the system's.

The group new members join (Johannes, 17 Nov 09:07): the register chose its Reviewers, with a
reason, so `project-settings` starts Add people and a new join link there; Letters of Sonstwo
never chose, so `other-project-settings` starts them at its Readers; `project-group`'s own new
join link starts at Contributors, the group it is made from; `join-link-contributors` is a
ready link into Contributors, as one made there, for `third-joiner` to land in; it shows on
`project-group` among Contributors' own links. `project-history` holds the register's rule
changes, each changed rule from its value before to its value after (the group new members
join: Readers to Reviewers; the first record only the values it set), and its groups' events,
DMW's own groups named in the reader's language. On `project-settings`, `reader`'s refusals
name the groups that give what she lacks: DMW's own in the reader's language, the register's
own groups by their name.

Who may do what of it, each a persona with custom groups (no starter group holds these splits):
`rule-keeper` is in the register's Rule keepers (View, Change rules) and changes the rule on
`project-settings` without managing people. `door-keeper` is in the Fictional chronicle's Door
keepers (View, Propose, Manage people, above Contributors and Releasers): the chronicle's new
members join Releasers, which gives Release the door keeper may not give, so Add people and both
New join links (`chronicle-settings`, `chronicle-releasers`) start at Readers, the least
powerful group the door keeper may give. `seminar-lead` is in Letters of Sonstwo's Seminar leads
(View, Manage people), ranked last but for Transcribers (View, Propose): the one group the
seminar lead may put people into, and one an invitation may not carry from them, so on
`other-project-settings` Add people starts at "No group chosen" with Transcribers to choose
(the server then refuses the addition, which gives Propose).

Walk 6's faults (18 Nov): `seminar-lead` may give no group of Letters of Sonstwo, so there Add
people and New join link show as unavailable, naming who may add people (Ada, the installation's
administrator). The Fictional diary's new members join its Transcribers, chosen with a reason:
`admin` deletes it on `diary-settings`, whose confirmation says new members join Readers then;
`diary-history` then says at the group's removal that they join Readers from then on, and the
rule's next change, made on `diary-settings`, reads from Readers there and on `diary-rules`;
`project-rules` shows `rule-keeper` the register's change "Readers → Reviewers".
"""

from __future__ import annotations

import os
import sys
import urllib.parse
from pathlib import Path
from typing import Final

from dmw.kernel.json_forms.readable import readable_json_text
from tests.e2e.permissions_world_api import PASSWORD, StackApi, grant_list, text_of
from tests.support import at, each

ADMINISTRATOR: Final = ("ada.admin@example.org", "Ada Fiktiva")
LEAD: Final = ("bruno.beispiel@example.org", "Bruno Beispiel")
READER: Final = ("clara.muster@example.org", "Clara Muster")
CONTRIBUTOR: Final = ("dora.fiktiv@example.org", "Dora Fiktiv")
BY_GROUP: Final = ("emil.erfunden@example.org", "Emil Erfunden")
INNER_GROUP: Final = ("hanna.hypothese@example.org", "Hanna Hypothese")
SIGNED_UP: Final = ("frieda.neu@example.org", "Frieda Neu")
"""A sign-up waiting for an administrator; signed in by form, never as a persona."""
INVITED_BY_LEAD: Final = ("pia.projekt@example.org", "Pia Projekt")
"""Accepted a project administrator's invitation; waits for an administrator."""
FIRST_JOINER: Final = ("kai.kommend@example.org", "Kai Kommend")
SECOND_JOINER: Final = ("lena.lernend@example.org", "Lena Lernend")
"""In no project: the walk's two people who join through `join-link`."""
USED_UP_BY: Final = ("max.mitglied@example.org", "Max Mitglied")
"""Joined the register's Readers through `join-link-used-up`, its one use."""
THIRD_JOINER: Final = ("nina.neuling@example.org", "Nina Neuling")
"""In no project: joins the register's Contributors through `join-link-contributors`."""
RULE_KEEPER: Final = ("rita.regel@example.org", "Rita Regel")
"""Changes the register's rules, manages none of its people."""
DOOR_KEEPER: Final = ("otto.ordner@example.org", "Otto Ordner")
"""Manages the chronicle's people, may not give its new-member group."""
SEMINAR_LEAD: Final = ("selma.seminar@example.org", "Selma Seminar")
"""Manages one group of Letters of Sonstwo, which an invitation may not carry from her."""


def _rule_change(api: StackApi, admin: str, register: str) -> list[str]:
    """One rule changed with a reason, beside the ones still at the installation's defaults,
    for the Rules tab; the kinds Curate can name."""
    settings_path = f"/projects/{register}/settings"
    project_settings = api.call("GET", settings_path, token=admin)
    rules = at(project_settings, "rules")
    assert isinstance(rules, dict)
    # The opposite of what the installation's defaults gave it, so it is a change either way.
    flipped = not rules["personal_skills_in_shared_threads"]
    changed = {**rules, "personal_skills_in_shared_threads": flipped}
    reason = (
        "Hosts may bring their own skills here." if flipped else "Shared Threads use shared skills."
    )
    rule_change = {"rules": changed, "reason": reason}
    api.call("PUT", settings_path, rule_change, token=admin)
    return [text_of(kind) for kind in each(project_settings, "curatable_item_kinds")]


def _groups(api: StackApi, admin: str, register: str) -> dict[str, str]:
    """The groups the redesign's screens show (R3-3; accounts.md GS-1 to GS-5), by name:
    Historians (View, Propose and the server's keys, with a reason) with Student assistants
    inside, included in the register with Curate switched on there for two kinds; the
    register's Reviewers (View, Curate one kind); Contributors with Releases; the register's
    list as the screens order it; and the starter groups by their system name."""
    kinds = _rule_change(api, admin, register)

    def group(name: str, parent: str | None = None) -> str:
        body = {"name": name, "parent_id": parent}
        created = api.call("POST", "/accounts/groups", body, status=201, token=admin)
        return text_of(at(created, "group_id"))

    historians = group("Historians")
    assistants = group("Student assistants", historians)
    # The server's keys spend money, so they are switched on with a reason (GS-4, Q-SK-1).
    keys = {
        "grants": grant_list("view", "propose", "server_keys"),
        "reason": "Historians run the regest extraction on the server's keys.",
    }
    api.call("PUT", f"/accounts/groups/{historians}/grants", keys, status=204, token=admin)
    made = api.call(
        "POST",
        f"/projects/{register}/groups",
        {"name": "Reviewers", "grants": grant_list("view", curating=kinds[2:3])},
        status=201,
        token=admin,
    )
    reviewers = text_of(at(made, "group_id"))
    curate_here = [{**grant, "override": "on"} for grant in grant_list(curating=kinds[:2])]
    api.call(
        "PUT",
        f"/projects/{register}/access/included/{historians}",
        # Including Historians brings their server's keys here, which needs a reason too.
        {"overrides": curate_here, "reason": "Historians run agents here on the server's keys."},
        status=204,
        token=admin,
    )
    access = api.call("GET", f"/projects/{register}/access", token=admin)
    starter = {
        text_of(at(listed, "system")): text_of(at(listed, "group_id"))
        for listed in each(access, "groups")
        if at(listed, "system") is not None
    }
    releasing = {"grants": grant_list("view", "propose", "release"), "reason": None}
    contributors = starter["contributors"]
    api.call("PUT", f"/accounts/groups/{contributors}/grants", releasing, status=204, token=admin)
    order = [
        starter["project_administrators"],
        starter["curators"],
        reviewers,
        contributors,
        historians,
        starter["readers"],
    ]
    reorder = {"group_ids": order, "revision": at(access, "revision")}
    api.call("PUT", f"/projects/{register}/access/order", reorder, token=admin)
    return {**starter, "historians": historians, "assistants": assistants, "reviewers": reviewers}


def _new_member_group(
    api: StackApi,
    admin: str,
    register: str,
    group: str,
    reason: str = "Newcomers review first and move on once they know the register.",
) -> None:
    """The register's new members join `group`, chosen with `reason` (accounts.md ST-1)."""
    settings_path = f"/projects/{register}/settings"
    rules = at(api.call("GET", settings_path, token=admin), "rules")
    assert isinstance(rules, dict)
    assert rules["new_member_group"] is None, rules
    choice = {
        "rules": {**rules, "new_member_group": group},
        "reason": reason,
    }
    api.call("PUT", settings_path, choice, token=admin)


def _project_group(api: StackApi, admin: str, project: str, name: str, *permissions: str) -> str:
    """One of `project`'s own groups, giving `permissions`."""
    body = {"name": name, "grants": grant_list(*permissions)}
    made = api.call("POST", f"/projects/{project}/groups", body, status=201, token=admin)
    return text_of(at(made, "group_id"))


def _starter_groups(api: StackApi, admin: str, project: str) -> tuple[dict[str, str], object]:
    """`project`'s starter groups by their system name, and its list's revision."""
    access = api.call("GET", f"/projects/{project}/access", token=admin)
    starter = {
        text_of(at(listed, "system")): text_of(at(listed, "group_id"))
        for listed in each(access, "groups")
        if at(listed, "system") is not None
    }
    return starter, at(access, "revision")


def _ungivable_preset(api: StackApi, admin: str) -> tuple[str, dict[str, str]]:
    """The Fictional chronicle, whose new members join Releasers (View, Propose, Release), and its
    Door keepers (View, Propose, Manage people) above Contributors and Releasers: the door keeper
    may put people into those but may not give Release. The project, and its groups by name."""
    made = api.call("POST", "/projects", {"name": "Fictional chronicle"}, status=201, token=admin)
    chronicle = text_of(at(made, "id"))
    releasers = _project_group(api, admin, chronicle, "Releasers", "view", "propose", "release")
    keepers = _project_group(
        api, admin, chronicle, "Door keepers", "view", "propose", "manage_people"
    )
    starter, revision = _starter_groups(api, admin, chronicle)
    order = [
        starter["project_administrators"],
        starter["curators"],
        keepers,
        starter["contributors"],
        releasers,
        starter["readers"],
    ]
    reorder = {"group_ids": order, "revision": revision}
    api.call("PUT", f"/projects/{chronicle}/access/order", reorder, token=admin)
    _new_member_group(api, admin, chronicle, releasers)
    return chronicle, {"releasers": releasers, "door-keepers": keepers}


def _nothing_to_preset(api: StackApi, admin: str, project: str) -> str:
    """Letters of Sonstwo's Seminar leads (View, Manage people), ranked last but for
    Transcribers (View, Propose), below Readers: the seminar lead may put people into
    Transcribers only, and may not give Propose, so an invitation carries no group from them.
    The Seminar leads' group."""
    leads = _project_group(api, admin, project, "Seminar leads", "view", "manage_people")
    transcribers = _project_group(api, admin, project, "Transcribers", "view", "propose")
    starter, revision = _starter_groups(api, admin, project)
    order = [
        starter["project_administrators"],
        starter["curators"],
        starter["contributors"],
        starter["readers"],
        leads,
        transcribers,
    ]
    reorder = {"group_ids": order, "revision": revision}
    api.call("PUT", f"/projects/{project}/access/order", reorder, token=admin)
    return leads


def _deletable_new_member_group(api: StackApi, admin: str) -> str:
    """The Fictional diary, whose new members join its Transcribers (View, Propose), chosen with
    a reason, for the walk to delete. The diary's ID."""
    diary = text_of(
        at(
            api.call("POST", "/projects", {"name": "Fictional diary"}, status=201, token=admin),
            "id",
        )
    )
    transcribers = _project_group(api, admin, diary, "Transcribers", "view", "propose")
    # Its own reason, not the register's (walk 7 of 18 Nov).
    _new_member_group(
        api, admin, diary, transcribers, "Fictional: the diary's newcomers transcribe first."
    )
    return diary


def _join_links(
    api: StackApi, lead: str, admin: str, project: str, group: str, *, contributors: str
) -> dict[str, str]:
    """The join links the walks open, by page name: one that admits two people, one used up
    and one revoked, each into `group`, and one into `contributors`, as made from its page (a
    join page's address carries the secret in its fragment, as the app's own addresses do)."""

    def make(maximum_uses: int, into: str = group) -> tuple[str, str]:
        body = {
            "project_id": project,
            "group_id": into,
            "lifetime_hours": 7 * 24,
            "maximum_uses": maximum_uses,
        }
        issued = api.call("POST", "/accounts/join-links", body, status=201, token=lead)
        return text_of(at(issued, "link", "id")), text_of(at(issued, "secret"))

    def address(secret: str) -> str:
        return f"/join#{urllib.parse.urlencode({'secret': secret})}"

    _, open_secret = make(2)
    _, used_up_secret = make(1)
    used_up_by = api.accept(api.invite(admin, USED_UP_BY[0]), USED_UP_BY[1])
    assert at(used_up_by, "user", "state") == "active", used_up_by
    joining = {"secret": used_up_secret}
    api.call("POST", "/accounts/join-links/join", joining, token=api.sign_in(USED_UP_BY[0]))
    revoked_id, revoked_secret = make(5)
    api.call("POST", f"/accounts/join-links/{revoked_id}/revoke", token=lead)
    _, contributors_secret = make(1, contributors)
    return {
        "join-link": address(open_secret),
        "join-link-contributors": address(contributors_secret),
        "join-link-used-up": address(used_up_secret),
        "join-link-revoked": address(revoked_secret),
    }


def stage(api: StackApi, setup_token: str) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    """The installation, then the personas and pages a walk uses."""
    administrator = {
        "setup_token": setup_token,
        "email": ADMINISTRATOR[0],
        "password": PASSWORD,
        "display_name": ADMINISTRATOR[1],
    }
    api.call("POST", "/accounts/first-administrator", administrator, status=201)
    admin = api.sign_in(ADMINISTRATOR[0])
    register = text_of(
        at(
            api.call("POST", "/projects", {"name": "Fictional register"}, status=201, token=admin),
            "id",
        )
    )
    other = api.call("POST", "/projects", {"name": "Letters of Sonstwo"}, status=201, token=admin)
    groups = _groups(api, admin, register)
    _new_member_group(api, admin, register, groups["reviewers"])
    keepers = _project_group(api, admin, register, "Rule keepers", "view", "change_rules")
    chronicle, chronicle_groups = _ungivable_preset(api, admin)
    seminar_leads = _nothing_to_preset(api, admin, text_of(at(other, "id")))
    diary = _deletable_new_member_group(api, admin)

    # People invited into no project, then put into groups through the group routes.
    users: dict[str, str] = {}
    for email, name in (
        LEAD,
        READER,
        CONTRIBUTOR,
        BY_GROUP,
        INNER_GROUP,
        FIRST_JOINER,
        SECOND_JOINER,
        THIRD_JOINER,
        RULE_KEEPER,
        DOOR_KEEPER,
        SEMINAR_LEAD,
    ):
        accepted = api.accept(api.invite(admin, email), name)
        assert at(accepted, "user", "state") == "active", accepted
        users[email] = text_of(at(accepted, "user", "id"))
    for group_id, email in (
        (groups["project_administrators"], LEAD[0]),
        (groups["readers"], READER[0]),
        (groups["contributors"], CONTRIBUTOR[0]),
        (groups["reviewers"], CONTRIBUTOR[0]),
        (groups["historians"], BY_GROUP[0]),
        (groups["assistants"], INNER_GROUP[0]),
        (keepers, RULE_KEEPER[0]),
        (chronicle_groups["door-keepers"], DOOR_KEEPER[0]),
        (seminar_leads, SEMINAR_LEAD[0]),
    ):
        api.call(
            "POST",
            f"/accounts/groups/{group_id}/members",
            {"user_id": users[email]},
            status=204,
            token=admin,
        )

    sign_up = {
        "email": SIGNED_UP[0],
        "password": PASSWORD,
        "display_name": SIGNED_UP[1],
        "locale": "en",
    }
    api.call("POST", "/accounts/registrations", sign_up, status=202)
    lead = api.sign_in(LEAD[0])
    api.accept(
        api.invite(
            lead,
            INVITED_BY_LEAD[0],
            groups=(groups["contributors"], groups["reviewers"]),
        ),
        INVITED_BY_LEAD[1],
    )
    historians = groups["historians"]
    # Into the register's Readers, with Historians, which the register includes.
    carried = (groups["readers"], historians)
    preview = api.invite(admin, "gustav.gast@example.org", groups=carried)
    api.invite(admin, "olga.oberhaupt@example.org", account_role="administrator")
    to_accept = {
        language: api.invite(admin, f"ida.{language}@example.org", groups=carried)
        for language in ("en", "de")
    }

    # The reader asks to propose changes, so the register's Access has a request to decide (GS-8).
    api.call(
        "POST",
        "/accounts/access-requests",
        {"project_id": register, "needs": "propose", "reason": "To correct the transcriptions"},
        status=201,
        token=api.sign_in(READER[0]),
    )

    def persona(person: tuple[str, str]) -> dict[str, str]:
        return {"email": person[0], "name": person[1], "password": PASSWORD}

    accounts = {
        "admin": persona(ADMINISTRATOR),
        "lead": persona(LEAD),
        "reader": persona(READER),
        "first-joiner": persona(FIRST_JOINER),
        "second-joiner": persona(SECOND_JOINER),
        "third-joiner": persona(THIRD_JOINER),
        "rule-keeper": persona(RULE_KEEPER),
        "door-keeper": persona(DOOR_KEEPER),
        "seminar-lead": persona(SEMINAR_LEAD),
    }
    access = f"/projects/{register}/settings/access"
    pages = {
        "accounts": "/administration/accounts",
        "groups": "/administration/groups",
        "group": f"/administration/groups/{historians}",
        "installation": "/administration/installation",
        "project-settings": access,
        "other-project-settings": f"/projects/{text_of(at(other, 'id'))}/settings/access",
        "chronicle-settings": f"/projects/{chronicle}/settings/access",
        "chronicle-releasers": (
            f"/projects/{chronicle}/settings/access/groups/{chronicle_groups['releasers']}"
        ),
        "project-group": f"{access}/groups/{groups['contributors']}",
        "included-group": f"{access}/groups/{historians}",
        "access-panel": f"{access}?person={users[BY_GROUP[0]]}",
        "project-rules": f"/projects/{register}/settings/rules",
        "project-history": f"/projects/{register}/settings/history",
        "diary-settings": f"/projects/{diary}/settings/access",
        "diary-history": f"/projects/{diary}/settings/history",
        "diary-rules": f"/projects/{diary}/settings/rules",
        "runs": "/threads",
        "invitation": f"/invitation#token={preview}",
        **{
            f"accept-{language}": f"/invitation#token={token}"
            for language, token in to_accept.items()
        },
        "sign-in": "/login",
        **_join_links(
            api, lead, admin, register, groups["readers"], contributors=groups["contributors"]
        ),
    }
    return accounts, pages


def main() -> int:
    if sys.argv[1:] != ["--sandbox-stage"]:
        sys.stderr.write(__doc__ or "")
        return 2
    out = Path(os.environ["SANDBOX_SEED_OUT"])
    accounts, pages = stage(
        StackApi(os.environ["SANDBOX_ORIGIN"]), os.environ["SANDBOX_SETUP_TOKEN"]
    )
    out.mkdir(parents=True, exist_ok=True)
    (out / "accounts.json").write_bytes(readable_json_text(accounts).encode("utf-8"))
    (out / "pages.json").write_bytes(readable_json_text(pages).encode("utf-8"))
    sys.stdout.write(
        f"Staged the permissions world: {len(accounts)} personas, {len(pages)} pages.\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
