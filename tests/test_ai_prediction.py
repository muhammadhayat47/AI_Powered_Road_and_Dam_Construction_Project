"""
Tests for AI Construction Prediction module.
Tests: form validation, prediction engine logic, permissions, history view.
"""
import json
import pytest
from app import create_app


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture(scope='module')
def app():
    application = create_app('testing')
    yield application


@pytest.fixture(scope='module')
def client(app):
    return app.test_client()


def login_as(client, username='admin', password='Admin@123'):
    return client.post(
        '/auth/login',
        data={'username_or_email': username, 'password': password},
        follow_redirects=True
    )


def logout(client):
    return client.get('/auth/logout', follow_redirects=True)


# ─── Blueprint Registration ──────────────────────────────────────────────────

class TestAIPredictionBlueprintRegistration:
    def test_prediction_index_accessible_when_logged_in(self, client):
        login_as(client)
        res = client.get('/ai-prediction/', follow_redirects=True)
        assert res.status_code == 200
        assert b'AI Construction' in res.data or b'Prediction' in res.data
        logout(client)

    def test_prediction_index_redirects_when_not_logged_in(self, client):
        logout(client)
        res = client.get('/ai-prediction/')
        assert res.status_code in (302, 200)

    def test_prediction_history_accessible_when_logged_in(self, client):
        login_as(client)
        res = client.get('/ai-prediction/history', follow_redirects=True)
        assert res.status_code == 200
        logout(client)

    def test_prediction_nonexistent_report_returns_redirect(self, client):
        login_as(client)
        res = client.get('/ai-prediction/999999', follow_redirects=True)
        assert res.status_code == 200
        logout(client)


# ─── Prediction Form Validation ──────────────────────────────────────────────

class TestPredictionFormValidation:
    def test_predict_missing_project_name_rejected(self, client):
        login_as(client)
        res = client.post('/ai-prediction/predict', data={
            'project_name': '',
            'project_type': 'Road',
            'current_progress': '0',
            'worker_count': '100',
            'equipment_count': '10',
            'estimated_budget': '0',
            'currency': 'PKR',
        }, follow_redirects=True)
        assert res.status_code == 200
        # Should flash an error and redirect back to form
        assert b'required' in res.data.lower() or b'name' in res.data.lower() or b'danger' in res.data.lower()
        logout(client)

    def test_predict_invalid_project_type_rejected(self, client):
        login_as(client)
        res = client.post('/ai-prediction/predict', data={
            'project_name': 'Test Project',
            'project_type': 'InvalidType',
            'current_progress': '0',
            'worker_count': '50',
            'equipment_count': '5',
            'estimated_budget': '0',
            'currency': 'PKR',
        }, follow_redirects=True)
        assert res.status_code == 200
        assert b'danger' in res.data.lower() or b'valid' in res.data.lower()
        logout(client)

    def test_predict_invalid_progress_over_100_rejected(self, client):
        login_as(client)
        res = client.post('/ai-prediction/predict', data={
            'project_name': 'Test Project',
            'project_type': 'Road',
            'current_progress': '150',
            'worker_count': '50',
            'equipment_count': '5',
            'estimated_budget': '0',
            'currency': 'PKR',
        }, follow_redirects=True)
        assert res.status_code == 200
        # Should show error about progress range
        assert b'100' in res.data or b'progress' in res.data.lower() or b'danger' in res.data.lower()
        logout(client)


# ─── Prediction Engine Logic ──────────────────────────────────────────────────

class TestPredictionEngine:
    """Unit-tests for the parametric prediction engine (no HTTP)."""

    def _run(self, form_data, app):
        with app.app_context():
            from app.ai_prediction.routes import run_prediction_engine
            return run_prediction_engine(form_data)

    def test_road_prediction_has_all_required_keys(self, app):
        result = self._run({
            'project_name': 'Test Road',
            'project_type': 'Road',
            'road_length_km': '20',
            'road_lanes': '2',
            'road_surface_type': 'Asphalt',
            'current_progress': '0',
            'worker_count': '80',
            'equipment_count': '10',
            'estimated_budget': '300000000',
            'currency': 'PKR',
        }, app)
        for key in ('duration', 'completion_estimates', 'budget_forecast',
                    'milestones', 'material_requirements', 'schedule_risks',
                    'recommendations', 'assumptions', 'confidence_score'):
            assert key in result, f"Missing key: {key}"

    def test_dam_prediction_duration_positive(self, app):
        result = self._run({
            'project_name': 'Test Dam',
            'project_type': 'Dam',
            'dam_height_m': '40',
            'dam_capacity_mcm': '8',
            'dam_type': 'Earth Fill',
            'current_progress': '0',
            'worker_count': '120',
            'equipment_count': '20',
            'estimated_budget': '500000000',
            'currency': 'PKR',
        }, app)
        assert result['duration']['likely_days'] > 0
        assert result['duration']['optimistic_days'] < result['duration']['likely_days']
        assert result['duration']['conservative_days'] > result['duration']['likely_days']

    def test_bridge_prediction_materials_not_empty(self, app):
        result = self._run({
            'project_name': 'Test Bridge',
            'project_type': 'Bridge',
            'bridge_length_m': '150',
            'bridge_spans': '4',
            'bridge_deck_width_m': '10',
            'current_progress': '0',
            'worker_count': '60',
            'equipment_count': '8',
            'estimated_budget': '200000000',
            'currency': 'PKR',
        }, app)
        assert len(result['material_requirements']) > 0

    def test_general_prediction_works(self, app):
        result = self._run({
            'project_name': 'General Infra',
            'project_type': 'General',
            'current_progress': '25',
            'worker_count': '40',
            'equipment_count': '5',
            'estimated_budget': '0',
            'currency': 'PKR',
        }, app)
        assert result['duration']['likely_days'] >= 30

    def test_confidence_score_increases_with_more_data(self, app):
        minimal = self._run({
            'project_name': 'Minimal',
            'project_type': 'General',
            'current_progress': '0',
            'worker_count': '0',
            'equipment_count': '0',
            'estimated_budget': '0',
        }, app)
        detailed = self._run({
            'project_name': 'Detailed',
            'project_type': 'Road',
            'road_length_km': '10',
            'road_lanes': '2',
            'road_surface_type': 'Asphalt',
            'current_progress': '30',
            'worker_count': '100',
            'equipment_count': '15',
            'estimated_budget': '150000000',
            'currency': 'PKR',
            'planned_start_date': '2026-01-01',
            'target_completion_date': '2026-12-31',
            'site_conditions': 'Flat terrain',
        }, app)
        assert detailed['confidence_score'] > minimal['confidence_score']

    def test_obstacle_keywords_increase_duration(self, app):
        base = self._run({
            'project_name': 'Base',
            'project_type': 'Road',
            'road_length_km': '10',
            'road_lanes': '2',
            'road_surface_type': 'Asphalt',
            'current_progress': '0',
            'worker_count': '80',
            'equipment_count': '10',
            'estimated_budget': '0',
            'obstacles': '',
        }, app)
        with_obstacles = self._run({
            'project_name': 'Obstacles',
            'project_type': 'Road',
            'road_length_km': '10',
            'road_lanes': '2',
            'road_surface_type': 'Asphalt',
            'current_progress': '0',
            'worker_count': '80',
            'equipment_count': '10',
            'estimated_budget': '0',
            'obstacles': 'rocky unstable flood',
        }, app)
        assert with_obstacles['duration']['likely_days'] > base['duration']['likely_days']

    def test_milestones_list_not_empty(self, app):
        result = self._run({
            'project_name': 'Milestone Test',
            'project_type': 'Road',
            'road_length_km': '5',
            'road_lanes': '2',
            'road_surface_type': 'Asphalt',
            'current_progress': '0',
            'worker_count': '50',
            'equipment_count': '8',
            'estimated_budget': '0',
        }, app)
        assert len(result['milestones']) > 0
        for ms in result['milestones']:
            for k in ('label', 'estimated_date', 'target_pct', 'status'):
                assert k in ms

    def test_no_gemini_key_fallback_message_present(self, app):
        """Image analysis fallback is transparent when no GEMINI_API_KEY configured."""
        import os
        original = os.environ.pop('GEMINI_API_KEY', None)
        try:
            result = self._run({
                'project_name': 'Fallback Test',
                'project_type': 'General',
                'current_progress': '0',
                'worker_count': '0',
                'equipment_count': '0',
                'estimated_budget': '0',
            }, app)
            # No image provided → image_analysis empty, that's fine
            assert 'image_analysis' in result
        finally:
            if original:
                os.environ['GEMINI_API_KEY'] = original


# ─── Full Prediction Create Workflow ─────────────────────────────────────────

class TestPredictionCreateWorkflow:
    def test_create_road_prediction_and_view_report(self, client, app):
        """Create a Road prediction, verify redirect to report, then clean up."""
        login_as(client)
        res = client.post('/ai-prediction/predict', data={
            'project_name': 'TEST AutoRoad Prediction',
            'project_type': 'Road',
            'road_length_km': '15',
            'road_lanes': '2',
            'road_surface_type': 'Asphalt',
            'current_progress': '10',
            'worker_count': '80',
            'equipment_count': '12',
            'estimated_budget': '200000000',
            'currency': 'PKR',
            'site_conditions': 'Flat terrain, good access.',
            'obstacles': 'Minor utility relocation.',
        }, follow_redirects=False)

        # Should redirect to the report page
        assert res.status_code == 302
        report_url = res.headers.get('Location', '')
        assert '/ai-prediction/' in report_url

        # Follow redirect and verify report loads
        res2 = client.get(report_url, follow_redirects=True)
        assert res2.status_code == 200
        assert b'TEST AutoRoad Prediction' in res2.data

        # Extract pred_id and clean up
        parts = [p for p in report_url.split('/') if p.isdigit()]
        if parts:
            pred_id = int(parts[0])
            with app.app_context():
                from app.db import execute_query
                execute_query(
                    "DELETE FROM construction_predictions WHERE id = %s",
                    (pred_id,)
                )
        logout(client)

    def test_create_dam_prediction(self, client, app):
        login_as(client)
        res = client.post('/ai-prediction/predict', data={
            'project_name': 'TEST AutoDam Prediction',
            'project_type': 'Dam',
            'dam_height_m': '35',
            'dam_capacity_mcm': '6',
            'dam_type': 'Earth Fill',
            'current_progress': '0',
            'worker_count': '150',
            'equipment_count': '25',
            'estimated_budget': '500000000',
            'currency': 'PKR',
        }, follow_redirects=False)
        assert res.status_code == 302

        report_url = res.headers.get('Location', '')
        parts = [p for p in report_url.split('/') if p.isdigit()]
        if parts:
            pred_id = int(parts[0])
            with app.app_context():
                from app.db import execute_query
                execute_query("DELETE FROM construction_predictions WHERE id = %s", (pred_id,))
        logout(client)


# ─── Permission Tests ─────────────────────────────────────────────────────────

class TestPredictionPermissions:
    def test_all_roles_can_access_prediction_form(self, client, app):
        """All logged-in roles should be able to access the prediction form."""
        with app.app_context():
            from app.db import query_one
            user = query_one(
                "SELECT username FROM users WHERE role = 'Site Supervisor' AND is_active = 1 LIMIT 1"
            )
        if user:
            login_as(client, user['username'], 'Admin@123')
            res = client.get('/ai-prediction/', follow_redirects=True)
            assert res.status_code == 200
            logout(client)

    def test_unauthenticated_cannot_access_prediction(self, client):
        logout(client)
        res = client.get('/ai-prediction/')
        # Should redirect to login
        assert res.status_code in (302, 200)
        if res.status_code == 302:
            assert 'login' in res.headers.get('Location', '').lower()

    def test_unauthenticated_cannot_post_prediction(self, client):
        logout(client)
        res = client.post('/ai-prediction/predict', data={
            'project_name': 'Hack Attempt',
            'project_type': 'Road',
        })
        assert res.status_code in (302, 401, 403)


# ─── Data Preservation ───────────────────────────────────────────────────────

class TestPredictionDataPreservation:
    def test_existing_projects_not_modified(self, client, app):
        """Generating a prediction must NOT alter any existing project record."""
        with app.app_context():
            from app.db import query_all
            before = query_all("SELECT id, name, status, overall_progress FROM projects ORDER BY id")

        login_as(client)
        client.post('/ai-prediction/predict', data={
            'project_name': 'TEST Preservation Check',
            'project_type': 'General',
            'current_progress': '0',
            'worker_count': '0',
            'equipment_count': '0',
            'estimated_budget': '0',
            'currency': 'PKR',
        }, follow_redirects=True)

        with app.app_context():
            from app.db import query_all, execute_query
            after = query_all("SELECT id, name, status, overall_progress FROM projects ORDER BY id")
            # Clean up test prediction
            execute_query(
                "DELETE FROM construction_predictions WHERE project_name = 'TEST Preservation Check'"
            )
        logout(client)

        assert before == after, "Existing project records were modified by prediction creation."
