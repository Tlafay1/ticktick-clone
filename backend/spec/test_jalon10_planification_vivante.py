"""Module 42 — Planification vivante, tests RÉELS (cf. docs/requirements/modules-36-41.md)."""
import pytest

from spec.test_jalon9_methode import (  # noqa: F401 — fixtures partagées
    clock, events, make_slot, me, objective, occurrences, paris, tick,
)

pytestmark = pytest.mark.spec


@pytest.fixture
def living(api, me, clock):  # noqa: F811
    assert api.patch("/api/method/config/", {"living_plan": True}, format="json").status_code == 200


def post(api, path, data=None):
    return api.post(path, data or {}, format="json")


def verify(api, occ, minutes):
    return post(api, f"/api/slot-occurrences/{occ['id']}/verify/", {"minutes": minutes})


class TestM42Eteinte:
    def test_eteinte_par_defaut_demarrer_honore(self, api, me, clock, objective):  # noqa: F811
        assert api.get("/api/method/config/").json()["living_plan"] is False
        make_slot(api, weekday=0)
        occ = occurrences(api)[0]
        assert verify(api, occ, 20).status_code == 400
        clock.at(12, 20, 30)
        tick()
        assert occurrences(api)[0]["opened_at"] is None
        assert post(api, f"/api/slot-occurrences/{occ['id']}/start/").json()["status"] == "honored"

    def test_eteinte_rien_ne_perime(self, api, me, clock, inbox):  # noqa: F811
        post(api, "/api/tasks/", {"title": "Plan", "plan_week": "2026-10-05"})
        tick()
        assert len(api.get("/api/tasks/").json()) == 1


class TestM42Verifie:
    def test_ouvert_seul_mais_jamais_valide_seul(self, api, living, clock, events, objective):  # noqa: F811
        """À l'heure dite, le créneau s'ouvre sans geste ; sans minutes vérifiées, il est raté."""
        make_slot(api, weekday=0)
        clock.at(12, 20, 30)
        tick()
        occ = occurrences(api)[0]
        assert occ["opened_at"] is not None and occ["status"] == "planned"
        clock.at(12, 21, 10)
        tick()
        assert occurrences(api)[0]["status"] == "missed"

    def test_demarrer_ne_suffit_pas(self, api, living, clock, events, objective):  # noqa: F811
        make_slot(api, weekday=0)
        occ = occurrences(api)[0]
        clock.at(12, 20, 30)
        body = post(api, f"/api/slot-occurrences/{occ['id']}/start/").json()
        assert body["status"] == "planned" and body["focus_session"]
        clock.at(12, 20, 50)
        tick()
        assert "slot.nudge" not in events.names()  # il a commencé : on ne relance pas
        clock.at(12, 21, 10)
        tick()
        assert occurrences(api)[0]["status"] == "missed"

    def test_honore_quand_les_minutes_y_sont(self, api, living, clock, objective):  # noqa: F811
        """25 min × 60 % = 15 min ; c'est un total, le renvoyer ne compte pas double."""
        make_slot(api, weekday=0)
        occ = occurrences(api)[0]
        assert occ["needed_minutes"] == 15
        clock.at(12, 20, 50)
        assert verify(api, occ, 8).json()["status"] == "planned"
        assert verify(api, occ, 8).json()["verified_minutes"] == 8
        assert verify(api, occ, 3).json()["verified_minutes"] == 8
        assert verify(api, occ, 15).json()["status"] == "honored"

    def test_jamais_plus_que_le_temps_ecoule(self, api, living, clock, objective):  # noqa: F811
        make_slot(api, weekday=0)
        occ = occurrences(api)[0]
        assert verify(api, occ, 20).status_code == 400  # 10 h : pas encore ouvert
        clock.at(12, 19, 35)
        assert verify(api, occ, 200).json()["verified_minutes"] == 5

    def test_jour_orange_dix_minutes(self, api, living, clock, objective):  # noqa: F811
        make_slot(api, weekday=0, duration_minutes=50)
        api.put("/api/method/day/", {"color": "orange"}, format="json")
        assert occurrences(api)[0]["needed_minutes"] == 10

    def test_rattrapage_verifie(self, api, living, clock, objective):  # noqa: F811
        make_slot(api, weekday=0)
        make_slot(api, weekday=6, start="16:00", kind="buffer")
        clock.at(12, 21, 10)
        tick()
        buffer = next(o for o in occurrences(api) if o["kind"] == "buffer")
        clock.at(18, 16, 20)
        verify(api, buffer, 15)
        assert {o["kind"]: o["status"] for o in occurrences(api)} == {
            "work": "recovered", "buffer": "honored"}


class TestM42Replanifier:
    def test_deplacer_ne_recree_pas_l_original(self, api, living, clock):  # noqa: F811
        make_slot(api, weekday=2, start="20:30")
        occ = occurrences(api)[0]
        res = post(api, f"/api/slot-occurrences/{occ['id']}/move/",
                   {"start_at": paris(15, 9).isoformat()})
        assert res.status_code == 200, res.json()
        week = occurrences(api)
        assert [(o["date"], o["moved_from"]) for o in week] == [("2026-10-15", "2026-10-14")]

    def test_deplacer_refuse_le_passe_et_le_trop_loin(self, api, living, clock):  # noqa: F811
        make_slot(api, weekday=2)
        url = f"/api/slot-occurrences/{occurrences(api)[0]['id']}/move/"
        assert post(api, url, {"start_at": paris(12, 9).isoformat()}).status_code == 400
        assert post(api, url, {"start_at": paris(30, 9).isoformat()}).status_code == 400

    def test_annuler_l_avenir_seulement_et_sans_joker(self, api, living, clock):  # noqa: F811
        make_slot(api, weekday=0, start="20:30")
        make_slot(api, weekday=2)
        monday, wednesday = occurrences(api)
        body = post(api, f"/api/slot-occurrences/{wednesday['id']}/cancel/").json()
        assert (body["status"], body["excuse_reason"]) == ("excused", "replan")
        clock.at(12, 20, 31)
        assert post(api, f"/api/slot-occurrences/{monday['id']}/cancel/").status_code == 400
        assert api.get("/api/method/today/").json()["jokers_remaining"] == 2

    def test_creneau_ponctuel(self, api, living, clock, objective):  # noqa: F811
        res = post(api, "/api/slot-occurrences/", {
            "start_at": paris(13, 9).isoformat(), "duration_minutes": 50,
            "task": objective["second"]["id"]})
        assert res.status_code == 201, res.json()
        assert res.json()["slot"] is None
        assert res.json()["next_action"]["id"] == objective["second"]["id"]

    def test_planning_montre_conflits_et_heures(self, api, me, living, clock, objective):  # noqa: F811
        from apps.calendars.models import CalendarEvent, CalendarSubscription

        sub = CalendarSubscription.objects.create(user=me, name="Agenda", url="https://x.test/a")
        CalendarEvent.objects.create(subscription=sub, uid="1", title="Dentiste",
                                     start=paris(14, 20), end=paris(14, 21))
        make_slot(api, weekday=0)
        make_slot(api, weekday=2, start="20:30")
        clock.at(12, 21, 10)
        tick()
        data = api.get("/api/method/planning/?start=2026-10-12&end=2026-10-18").json()
        assert [o["conflicts"] for o in data["occurrences"]] == [[], ["Dentiste"]]
        assert data["hours"] == [{"weekday": 0, "hour": 20, "honored": 0, "missed": 1}]


class TestM42TachesDePlan:
    def test_perimee_archivee_jamais_en_retard(self, api, living, clock, inbox):  # noqa: F811
        mine = post(api, "/api/tasks/", {"title": "Impôts", "due_date": paris(13, 9).isoformat()}).json()
        plan = post(api, "/api/tasks/", {"title": "Lire", "plan_week": "2026-10-14"}).json()
        assert plan["plan_week"] == "2026-10-12"  # ramené au lundi
        tick()
        assert len(api.get("/api/tasks/").json()) == 2
        clock.at(19, 0, 5)
        tick()
        assert [t["id"] for t in api.get("/api/tasks/").json()] == [mine["id"]]
        assert [t["id"] for t in api.get("/api/tasks/?archived=1").json()] == [plan["id"]]
        assert api.get(f"/api/tasks/{plan['id']}/activity/").json()[0]["action"] == "expired"
        # Ressortie du grenier, elle y reste sortie.
        post(api, f"/api/tasks/{plan['id']}/unarchive/")
        tick()
        assert len(api.get("/api/tasks/").json()) == 2

    def test_retouchee_par_lui_elle_devient_la_sienne(self, api, living, clock, inbox):  # noqa: F811
        plan = post(api, "/api/tasks/", {"title": "Lire", "plan_week": "2026-10-12"}).json()
        agent = api.patch(f"/api/tasks/{plan['id']}/", {"title": "Lire p. 1"}, format="json",
                          HTTP_X_ACTOR="agent:rem").json()
        assert agent["plan_week"] == "2026-10-12"
        mine = api.patch(f"/api/tasks/{plan['id']}/", {"title": "Lire tout"}, format="json").json()
        assert mine["plan_week"] is None

    def test_le_silence_accepte_a_la_revue(self, api, living, clock, objective):  # noqa: F811
        make_slot(api, weekday=0)
        plan = post(api, "/api/tasks/", {"title": "Plan", "proposed": True,
                                         "plan_week": "2026-10-19"}).json()
        autre = post(api, "/api/tasks/", {"title": "Idée", "proposed": True}).json()
        from apps.tasks.models import Task
        Task.objects.filter(pk__in=[plan["id"], autre["id"]]).update(created_at=clock.now)
        clock.at(18, 19)
        tick()
        assert Task.objects.get(pk=plan["id"]).proposed is True
        clock.at(18, 21, 1)
        tick()
        assert Task.objects.get(pk=plan["id"]).proposed is False
        assert Task.objects.get(pk=autre["id"]).proposed is True  # sans semaine : à valider

    def test_micro_etape_portee_par_le_creneau(self, api, living, clock, events, objective):  # noqa: F811
        api.patch(f"/api/tasks/{objective['first']['id']}/",
                  {"next_step": "Ouvre le lab et lis l'énoncé"}, format="json")
        make_slot(api, weekday=0)
        clock.at(12, 20, 30)
        tick()
        due = events.of("slot.due")[0]["data"]
        assert due["next_action"]["next_step"] == "Ouvre le lab et lis l'énoncé"
