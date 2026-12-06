"""
AI Construction Prediction & Future Report Module
InfraOps AI — Roads & Dams Construction Management System

Heuristic / parametric engineering forecasting engine.
Uses local PIL image analysis + optional GEMINI_API_KEY vision fallback.
All predictions are clearly labeled as estimates based on parametric models.
"""

import os
import json
import math
import uuid
import urllib.request
import urllib.error
from datetime import datetime, date, timedelta
from decimal import Decimal

from flask import (
    render_template, redirect, url_for, flash, request,
    session, abort, current_app, jsonify
)
from werkzeug.utils import secure_filename

from app.ai_prediction import bp
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required
from app.db import query_all, query_one, execute_query, get_db

# ─── Constants ──────────────────────────────────────────────────────────────

ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif', 'bmp'}
UPLOAD_FOLDER_REL = os.path.join('static', 'uploads', 'site_images')

# Months with high construction risk (monsoon in Pakistan + winter)
HIGH_RISK_MONTHS = {7, 8, 12, 1}   # July, Aug = monsoon; Dec, Jan = winter

# ─── Utility Helpers ────────────────────────────────────────────────────────

def allowed_image_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS


def get_upload_dir():
    base = current_app.root_path
    upload_dir = os.path.join(base, 'static', 'uploads', 'site_images')
    os.makedirs(upload_dir, exist_ok=True)
    return upload_dir


def analyze_image_pil(filepath):
    """Local PIL-based image analysis — no credentials required."""
    result = {
        'analyzed': False,
        'method': 'local_pil',
        'format': None,
        'width': None,
        'height': None,
        'mode': None,
        'aspect_ratio': None,
        'file_size_kb': None,
        'observations': [],
        'disclaimer': (
            'Image analysis is limited to format, dimensions, and colour statistics '
            'using local PIL inspection. No subsurface conditions, structural integrity, '
            'or safety certifications can be inferred from a photograph.'
        )
    }
    try:
        from PIL import Image
        with Image.open(filepath) as img:
            result['analyzed'] = True
            result['format'] = img.format or 'Unknown'
            result['width'], result['height'] = img.size
            result['mode'] = img.mode
            if result['height']:
                result['aspect_ratio'] = round(result['width'] / result['height'], 2)
            result['file_size_kb'] = round(os.path.getsize(filepath) / 1024, 1)

            observations = []
            if result['width'] >= 1920:
                observations.append('High-resolution image — good detail potential.')
            if result['aspect_ratio'] and result['aspect_ratio'] > 1.7:
                observations.append('Wide/panoramic aspect ratio — possibly a site overview.')
            elif result['aspect_ratio'] and result['aspect_ratio'] < 0.7:
                observations.append('Portrait orientation — possibly close-up or elevation view.')

            # Basic colour stats
            try:
                rgb = img.convert('RGB')
                pixels = list(rgb.getdata())
                n = len(pixels)
                if n > 0:
                    avg_r = sum(p[0] for p in pixels) / n
                    avg_g = sum(p[1] for p in pixels) / n
                    avg_b = sum(p[2] for p in pixels) / n
                    if avg_r > 160 and avg_g > 140:
                        observations.append('Image appears bright/well-lit — suitable for review.')
                    elif avg_r < 80 and avg_g < 80 and avg_b < 80:
                        observations.append('Image appears dark — consider retaking in better light.')
                    if avg_g > avg_r * 1.1 and avg_g > avg_b * 1.1:
                        observations.append('Greenish tones detected — possible vegetation or foliage area.')
                    elif avg_b > avg_r * 1.05 and avg_b > avg_g * 1.05:
                        observations.append('Blueish tones detected — possibly water body or sky-dominant shot.')
                    elif avg_r > 150 and avg_g > 120 and avg_b < 100:
                        observations.append('Warm/earthy tones detected — consistent with soil or concrete surfaces.')
            except Exception:
                pass

            result['observations'] = observations
    except ImportError:
        result['error'] = 'Pillow (PIL) is not installed. Install it with: pip install Pillow'
    except Exception as e:
        result['error'] = str(e)
    return result


def analyze_image_gemini(filepath, gemini_api_key, project_type, project_name):
    """
    Optional Gemini Vision API analysis.
    Only called when GEMINI_API_KEY is present in environment.
    Falls back gracefully if unavailable.
    """
    result = {'analyzed': False, 'method': 'gemini_vision', 'text': '', 'error': None}
    try:
        import base64
        with open(filepath, 'rb') as f:
            image_data = base64.b64encode(f.read()).decode('utf-8')

        ext = filepath.rsplit('.', 1)[-1].lower()
        mime_map = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png',
                    'webp': 'image/webp', 'gif': 'image/gif', 'bmp': 'image/bmp'}
        mime_type = mime_map.get(ext, 'image/jpeg')

        prompt = (
            f"You are a civil engineering assistant reviewing a construction site photograph for a "
            f"{project_type} project called '{project_name}'. "
            "Describe visible construction activities, materials, equipment, site conditions, "
            "and any obvious safety or progress observations. "
            "Keep your response factual and under 200 words. "
            "Do not make structural or safety certifications."
        )

        payload = json.dumps({
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime_type, "data": image_data}}
                ]
            }]
        }).encode('utf-8')

        api_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_api_key}"
        req = urllib.request.Request(
            api_url,
            data=payload,
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            candidates = data.get('candidates', [])
            if candidates:
                text = candidates[0].get('content', {}).get('parts', [{}])[0].get('text', '')
                result['analyzed'] = True
                result['text'] = text
            else:
                result['error'] = 'No candidates returned from Gemini API.'
    except urllib.error.HTTPError as e:
        result['error'] = f'Gemini API HTTP error {e.code}: {e.reason}'
    except Exception as e:
        result['error'] = str(e)
    return result


# ─── Parametric Prediction Engine ────────────────────────────────────────────

def run_prediction_engine(form_data, image_analysis=None):
    """
    Heuristic parametric engineering forecasting engine.

    Returns a structured prediction_report dict with:
    - summary, duration estimates, milestones, budget forecasts,
      material requirements, schedule risks, recommendations,
      confidence score & assumptions.
    """
    ptype = form_data.get('project_type', 'General')
    pname = form_data.get('project_name', 'Unnamed Project')
    progress = float(form_data.get('current_progress', 0) or 0)
    workers = int(form_data.get('worker_count', 0) or 0)
    equipment = int(form_data.get('equipment_count', 0) or 0)
    budget = float(form_data.get('estimated_budget', 0) or 0)
    currency = form_data.get('currency', 'PKR')
    site_conditions = form_data.get('site_conditions', '')
    obstacles = form_data.get('obstacles', '')

    # Parse planned dates
    planned_start = None
    target_end = None
    try:
        ps = form_data.get('planned_start_date', '')
        if ps:
            planned_start = datetime.strptime(ps, '%Y-%m-%d').date()
    except ValueError:
        pass
    try:
        te = form_data.get('target_completion_date', '')
        if te:
            target_end = datetime.strptime(te, '%Y-%m-%d').date()
    except ValueError:
        pass

    today = date.today()
    planned_duration_days = None
    elapsed_days = None
    if planned_start and target_end:
        planned_duration_days = (target_end - planned_start).days
        elapsed_days = max(0, (today - planned_start).days)

    # ── Type-specific dimension parameters ──────────────────────────────────
    dim = {}
    if ptype == 'Road':
        dim['length_km'] = float(form_data.get('road_length_km', 10) or 10)
        dim['lanes'] = int(form_data.get('road_lanes', 2) or 2)
        dim['surface_type'] = form_data.get('road_surface_type', 'Asphalt')
        # Base: 60 days per km per 2 lanes, adjusted by workforce
        base_duration = dim['length_km'] * 60 * (dim['lanes'] / 2)
        worker_factor = max(0.5, 1.0 - (workers - 50) * 0.003) if workers > 50 else max(0.5, 1 + (50 - workers) * 0.005)
        duration_likely = base_duration * worker_factor

        # Material estimates
        mat_cement_t = round(dim['length_km'] * dim['lanes'] * 120, 0)     # tonnes/km/lane
        mat_asphalt_t = round(dim['length_km'] * dim['lanes'] * 800, 0) if dim['surface_type'] == 'Asphalt' else 0
        mat_aggregate_t = round(dim['length_km'] * dim['lanes'] * 1500, 0)
        mat_steel_t = round(dim['length_km'] * dim['lanes'] * 8, 0)
        mat_fuel_l = round(duration_likely * 2000, 0)                       # litres/day
        materials = {
            'Cement': f"{mat_cement_t:,.0f} tonnes",
            'Aggregate / Sub-base': f"{mat_aggregate_t:,.0f} tonnes",
            'Asphalt (Wearing Course)': f"{mat_asphalt_t:,.0f} tonnes" if mat_asphalt_t else 'N/A',
            'Reinforcement Steel': f"{mat_steel_t:,.0f} tonnes",
            'Diesel / Fuel': f"{mat_fuel_l:,.0f} litres (est.)"
        }
        cost_per_km = {
            'Asphalt': 15_000_000,
            'Concrete': 22_000_000,
        }.get(dim['surface_type'], 18_000_000)
        parametric_cost = dim['length_km'] * dim['lanes'] * cost_per_km

    elif ptype == 'Dam':
        dim['height_m'] = float(form_data.get('dam_height_m', 30) or 30)
        dim['capacity_mcm'] = float(form_data.get('dam_capacity_mcm', 5) or 5)
        dim['dam_type'] = form_data.get('dam_type', 'Earth Fill')
        base_duration = dim['height_m'] * 15 + dim['capacity_mcm'] * 30
        worker_factor = max(0.55, 1.0 - (workers - 100) * 0.002) if workers > 100 else max(0.55, 1 + (100 - workers) * 0.004)
        duration_likely = base_duration * worker_factor

        mat_cement_t = round(dim['height_m'] * dim['capacity_mcm'] * 500, 0)
        mat_steel_t = round(dim['height_m'] * dim['capacity_mcm'] * 80, 0)
        mat_aggregate_t = round(dim['height_m'] * dim['capacity_mcm'] * 2000, 0)
        mat_fuel_l = round(duration_likely * 3000, 0)
        materials = {
            'Cement': f"{mat_cement_t:,.0f} tonnes",
            'Reinforcement Steel': f"{mat_steel_t:,.0f} tonnes",
            'Aggregate / Fill Material': f"{mat_aggregate_t:,.0f} tonnes",
            'Concrete (Structural)': f"{round(mat_cement_t * 6.5):,.0f} tonnes",
            'Diesel / Fuel': f"{mat_fuel_l:,.0f} litres (est.)"
        }
        parametric_cost = dim['height_m'] * dim['capacity_mcm'] * 8_000_000

    elif ptype == 'Bridge':
        dim['length_m'] = float(form_data.get('bridge_length_m', 100) or 100)
        dim['spans'] = int(form_data.get('bridge_spans', 3) or 3)
        dim['deck_width_m'] = float(form_data.get('bridge_deck_width_m', 8) or 8)
        base_duration = dim['length_m'] * 1.2 + dim['spans'] * 30
        worker_factor = max(0.6, 1.0 - (workers - 60) * 0.003) if workers > 60 else max(0.6, 1 + (60 - workers) * 0.004)
        duration_likely = base_duration * worker_factor

        mat_cement_t = round(dim['length_m'] * dim['deck_width_m'] * 0.4, 0)
        mat_steel_t = round(dim['length_m'] * dim['deck_width_m'] * 0.15, 0)
        mat_aggregate_t = round(dim['length_m'] * dim['deck_width_m'] * 1.2, 0)
        mat_fuel_l = round(duration_likely * 1800, 0)
        materials = {
            'Cement': f"{mat_cement_t:,.0f} tonnes",
            'Structural Steel / Rebar': f"{mat_steel_t:,.0f} tonnes",
            'Aggregate / Formwork Fill': f"{mat_aggregate_t:,.0f} tonnes",
            'Diesel / Fuel': f"{mat_fuel_l:,.0f} litres (est.)"
        }
        parametric_cost = dim['length_m'] * dim['deck_width_m'] * dim['spans'] * 1_200_000

    else:  # General / Other Infrastructure
        base_duration = 180
        worker_factor = max(0.5, 1.0 - (workers - 50) * 0.003) if workers > 50 else max(0.5, 1 + (50 - workers) * 0.005)
        duration_likely = base_duration * worker_factor
        mat_cement_t = 500
        mat_steel_t = 80
        mat_fuel_l = round(duration_likely * 1500, 0)
        materials = {
            'Cement': f"{mat_cement_t:,} tonnes (estimate)",
            'Steel': f"{mat_steel_t:,} tonnes (estimate)",
            'Diesel / Fuel': f"{mat_fuel_l:,.0f} litres (est.)"
        }
        parametric_cost = budget if budget > 0 else 50_000_000

    # ── Duration & Completion Estimates ─────────────────────────────────────
    # Adjust for obstacles / difficult conditions
    obstacle_factor = 1.0
    obs_lower = (obstacles or '').lower()
    cond_lower = (site_conditions or '').lower()
    if any(w in obs_lower for w in ['rocky', 'unstable', 'flood', 'landslide', 'fault']):
        obstacle_factor += 0.20
    if any(w in obs_lower for w in ['river', 'bridge', 'utility']):
        obstacle_factor += 0.10
    if any(w in cond_lower for w in ['remote', 'difficult', 'monsoon', 'high altitude']):
        obstacle_factor += 0.15

    duration_likely = max(30, duration_likely * obstacle_factor)
    duration_optimistic = round(duration_likely * 0.80)
    duration_conservative = round(duration_likely * 1.30)
    duration_likely = round(duration_likely)

    # Completion date estimates
    start_ref = planned_start or today
    est_finish_likely = start_ref + timedelta(days=duration_likely)
    est_finish_optimistic = start_ref + timedelta(days=duration_optimistic)
    est_finish_conservative = start_ref + timedelta(days=duration_conservative)

    # If project is underway, account for remaining work
    remaining_pct = max(0, 100 - progress)
    if planned_duration_days and elapsed_days is not None and progress > 0:
        if progress > 0:
            rate_per_day = progress / max(1, elapsed_days)
            days_remaining = remaining_pct / max(0.01, rate_per_day)
        else:
            days_remaining = duration_likely * (remaining_pct / 100)
        est_finish_likely = today + timedelta(days=round(days_remaining))
        est_finish_optimistic = today + timedelta(days=round(days_remaining * 0.80))
        est_finish_conservative = today + timedelta(days=round(days_remaining * 1.30))

    # ── Budget Forecast ──────────────────────────────────────────────────────
    if budget > 0:
        cost_baseline = budget
        variance_note = f"User-provided budget: {currency} {budget:,.0f}"
    else:
        cost_baseline = parametric_cost
        variance_note = f"Parametric estimate based on project scope (no budget provided)."

    cost_optimistic = round(cost_baseline * 0.90)
    cost_likely = round(cost_baseline * 1.00)
    cost_conservative = round(cost_baseline * 1.25)

    # ── Milestones ───────────────────────────────────────────────────────────
    milestones = []
    ms_labels = {
        'Road':    ['Survey & Design', 'Land Clearance', 'Sub-grade Preparation', 'Base Course Laying',
                    'Wearing Course / Surfacing', 'Drainage & Side Works', 'Marking & Handover'],
        'Dam':     ['Survey & Geotechnical Study', 'Diversion & Coffer Dam', 'Foundation Excavation',
                    'Core Placement', 'Structural Fill & Compaction', 'Spillway & Sluice Works',
                    'Reservoir Fill & Testing', 'Handover & Commissioning'],
        'Bridge':  ['Survey & Soil Investigation', 'Piling & Foundation', 'Substructure (Piers/Abutments)',
                    'Superstructure (Deck & Girders)', 'Railing, Road Surface & Drainage', 'Load Testing',
                    'Handover'],
    }.get(ptype, ['Planning & Design', 'Site Preparation', 'Phase 1 Construction',
                  'Phase 2 Construction', 'Finishing & Testing', 'Handover'])

    ms_count = len(ms_labels)
    for i, label in enumerate(ms_labels):
        ms_day = round(duration_likely * (i + 1) / ms_count)
        ms_date = start_ref + timedelta(days=ms_day)
        ms_pct = round((i + 1) / ms_count * 100)
        status = 'Completed' if ms_pct <= progress else ('In Progress' if ms_pct <= progress + 15 else 'Upcoming')
        milestones.append({
            'label': label,
            'estimated_date': ms_date.strftime('%b %Y'),
            'target_pct': ms_pct,
            'status': status
        })

    # ── Schedule Risk ────────────────────────────────────────────────────────
    risks = []
    start_month = (planned_start or today).month
    end_month = est_finish_likely.month

    if start_month in HIGH_RISK_MONTHS or end_month in HIGH_RISK_MONTHS:
        risks.append({
            'category': 'Weather / Monsoon',
            'level': 'High',
            'detail': 'Project timeline overlaps with monsoon (Jul–Aug) or winter freeze (Dec–Jan) months. '
                      'Budget for delays of 4–8 weeks and protect earthworks with temporary drainage.'
        })
    if obstacle_factor > 1.15:
        risks.append({
            'category': 'Geotechnical / Site',
            'level': 'High',
            'detail': 'Noted site obstacles (rocky terrain, unstable ground, or flooding history) significantly '
                      'increase duration and cost risk. Conduct detailed soil/rock investigation before mobilisation.'
        })
    if workers < 30:
        risks.append({
            'category': 'Labour Shortage',
            'level': 'Medium',
            'detail': f'Declared workforce ({workers} workers) is low for this project type. '
                      'Consider labour recruitment plan or productivity targets to avoid delays.'
        })
    if equipment < 5:
        risks.append({
            'category': 'Equipment Availability',
            'level': 'Medium',
            'detail': f'Declared equipment count ({equipment} units) may be insufficient for planned duration. '
                      'Identify equipment mobilisation timeline and backup hire sources.'
        })
    if not risks:
        risks.append({
            'category': 'General Construction',
            'level': 'Low',
            'detail': 'No major risk flags detected from provided parameters. Monitor progress monthly '
                      'against planned milestones.'
        })

    # ── Confidence Score ─────────────────────────────────────────────────────
    score = 60  # base
    if planned_start and target_end:
        score += 10
    if workers > 0:
        score += 5
    if equipment > 0:
        score += 5
    if budget > 0:
        score += 10
    if ptype != 'General':
        score += 5
    if site_conditions:
        score += 5
    score = min(95, score)

    # ── Recommendations ──────────────────────────────────────────────────────
    recommendations = [
        f'Mobilise site team early and complete survey/design phase before ground-breaking.',
        f'Maintain a contingency fund of 15–20% above baseline budget ({currency} {round(cost_conservative * 0.15):,.0f} – {round(cost_conservative * 0.20):,.0f}).',
        'Establish weekly progress review meetings aligned with the milestone schedule.',
    ]
    if any(r['level'] == 'High' for r in risks):
        recommendations.insert(0, 'Address HIGH-level risks before construction mobilisation.')
    if progress > 0 and planned_duration_days and elapsed_days:
        expected_progress = round(elapsed_days / planned_duration_days * 100, 1)
        if progress < expected_progress - 10:
            recommendations.insert(0, f'Project is behind schedule ({progress}% actual vs {expected_progress}% expected). Review bottlenecks immediately.')

    return {
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'project_name': pname,
        'project_type': ptype,
        'currency': currency,
        'confidence_score': score,
        'dimensions': dim,
        'duration': {
            'optimistic_days': duration_optimistic,
            'likely_days': duration_likely,
            'conservative_days': duration_conservative,
            'unit': 'calendar days'
        },
        'completion_estimates': {
            'optimistic': est_finish_optimistic.strftime('%d %b %Y'),
            'likely': est_finish_likely.strftime('%d %b %Y'),
            'conservative': est_finish_conservative.strftime('%d %b %Y'),
        },
        'budget_forecast': {
            'optimistic': cost_optimistic,
            'likely': cost_likely,
            'conservative': cost_conservative,
            'variance_note': variance_note,
        },
        'milestones': milestones,
        'material_requirements': materials,
        'schedule_risks': risks,
        'recommendations': recommendations,
        'image_analysis': image_analysis or {},
        'assumptions': [
            'Duration estimates are parametric and based on industry benchmarks for Pakistan construction context.',
            'Material quantities are approximate; detailed BOQ (Bill of Quantities) is required for procurement.',
            'Budget forecasts assume standard market rates; actual costs depend on current material prices, labour market, and site conditions.',
            'Weather risk is based on calendar months only; actual seasonal patterns vary by region.',
            'This report does NOT constitute a certified engineering estimate, structural assessment, or EPC bid.'
        ]
    }


# ─── Routes ──────────────────────────────────────────────────────────────────

@bp.route('/', methods=['GET'])
@login_required
@permission_required('ai_prediction', 'view')
def index():
    """AI Construction Prediction input form."""
    projects = query_all("SELECT id, name, type FROM projects ORDER BY name ASC")
    return render_template(
        'ai_prediction/index.html',
        projects=projects,
        page_title='AI Construction Prediction',
        page_subtitle='Parametric Engineering Forecast Engine'
    )


@bp.route('/predict', methods=['POST'])
@login_required
@permission_required('ai_prediction', 'create')
def predict():
    """Process prediction form, run engine, save to DB, redirect to report."""
    user_id = session.get('user_id')
    form = request.form

    # Validate required fields
    project_name = form.get('project_name', '').strip()
    project_type = form.get('project_type', '').strip()
    if not project_name:
        flash('Project name is required.', 'danger')
        return redirect(url_for('ai_prediction.index'))
    if project_type not in ('Road', 'Dam', 'Bridge', 'General'):
        flash('Please select a valid project type.', 'danger')
        return redirect(url_for('ai_prediction.index'))

    # Validate numeric inputs
    try:
        progress = float(form.get('current_progress', 0) or 0)
        if not (0 <= progress <= 100):
            raise ValueError('Progress out of range')
    except ValueError:
        flash('Current progress must be between 0 and 100.', 'danger')
        return redirect(url_for('ai_prediction.index'))

    try:
        workers = int(form.get('worker_count', 0) or 0)
        equipment = int(form.get('equipment_count', 0) or 0)
        budget = float(form.get('estimated_budget', 0) or 0)
        if workers < 0 or equipment < 0 or budget < 0:
            raise ValueError('Negative values')
    except ValueError:
        flash('Worker count, equipment count, and budget must be non-negative numbers.', 'danger')
        return redirect(url_for('ai_prediction.index'))

    # Handle optional linked project
    project_id = None
    linked_pid = form.get('project_id', '').strip()
    if linked_pid:
        try:
            pid = int(linked_pid)
            existing = query_one("SELECT id, name FROM projects WHERE id = %s", (pid,))
            if existing:
                project_id = pid
        except (ValueError, TypeError):
            pass

    # Handle image upload
    image_filename = None
    image_analysis = {}
    uploaded_file = request.files.get('site_image')
    if uploaded_file and uploaded_file.filename:
        if allowed_image_file(uploaded_file.filename):
            ext = uploaded_file.filename.rsplit('.', 1)[1].lower()
            safe_name = f"{uuid.uuid4().hex}.{ext}"
            upload_dir = get_upload_dir()
            filepath = os.path.join(upload_dir, safe_name)
            uploaded_file.save(filepath)
            image_filename = safe_name

            # Local PIL analysis (always)
            pil_result = analyze_image_pil(filepath)
            image_analysis['pil'] = pil_result

            # Optional Gemini Vision API
            gemini_key = os.environ.get('GEMINI_API_KEY', '').strip()
            if gemini_key:
                gemini_result = analyze_image_gemini(
                    filepath, gemini_key, project_type, project_name
                )
                image_analysis['gemini'] = gemini_result
            else:
                image_analysis['gemini'] = {
                    'analyzed': False,
                    'method': 'gemini_vision',
                    'error': None,
                    'disclaimer': (
                        'Gemini Vision API is not configured. '
                        'Set the GEMINI_API_KEY environment variable to enable AI-powered image analysis. '
                        'Local PIL analysis is shown above.'
                    )
                }
        else:
            flash('Invalid image format. Allowed: PNG, JPG, JPEG, WEBP, GIF, BMP.', 'warning')

    # Build dimensions JSON
    dim_data = {}
    if project_type == 'Road':
        dim_data = {
            'length_km': form.get('road_length_km', ''),
            'lanes': form.get('road_lanes', ''),
            'surface_type': form.get('road_surface_type', '')
        }
    elif project_type == 'Dam':
        dim_data = {
            'height_m': form.get('dam_height_m', ''),
            'capacity_mcm': form.get('dam_capacity_mcm', ''),
            'dam_type': form.get('dam_type', '')
        }
    elif project_type == 'Bridge':
        dim_data = {
            'length_m': form.get('bridge_length_m', ''),
            'spans': form.get('bridge_spans', ''),
            'deck_width_m': form.get('bridge_deck_width_m', '')
        }

    # Run the parametric prediction engine
    report = run_prediction_engine(dict(form), image_analysis if image_analysis else None)
    report_json = json.dumps(report, default=str)

    # Save to database
    result = execute_query(
        """INSERT INTO construction_predictions
           (project_id, user_id, project_name, project_type, dimensions_json,
            planned_start_date, target_completion_date, current_progress,
            worker_count, equipment_count, estimated_budget, currency,
            materials_summary, site_conditions, obstacles,
            image_filename, image_analysis_json, prediction_report_json)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (
            project_id, user_id, project_name, project_type,
            json.dumps(dim_data) if dim_data else None,
            form.get('planned_start_date') or None,
            form.get('target_completion_date') or None,
            progress, workers, equipment, budget,
            form.get('currency', 'PKR'),
            form.get('materials_summary', ''),
            form.get('site_conditions', ''),
            form.get('obstacles', ''),
            image_filename,
            json.dumps(image_analysis) if image_analysis else None,
            report_json
        )
    )
    pred_id = result['lastrowid']
    flash('AI Construction Prediction generated successfully!', 'success')
    return redirect(url_for('ai_prediction.report', pred_id=pred_id))


@bp.route('/<int:pred_id>', methods=['GET'])
@login_required
@permission_required('ai_prediction', 'view')
def report(pred_id):
    """Display a prediction report."""
    pred = query_one(
        """SELECT cp.*, u.full_name AS created_by_name, p.name AS linked_project_name
           FROM construction_predictions cp
           LEFT JOIN users u ON cp.user_id = u.id
           LEFT JOIN projects p ON cp.project_id = p.id
           WHERE cp.id = %s""",
        (pred_id,)
    )
    if not pred:
        flash('Prediction report not found.', 'danger')
        return redirect(url_for('ai_prediction.history'))

    try:
        report_data = json.loads(pred['prediction_report_json'])
    except (json.JSONDecodeError, TypeError):
        report_data = {}

    image_analysis = {}
    if pred.get('image_analysis_json'):
        try:
            image_analysis = json.loads(pred['image_analysis_json'])
        except (json.JSONDecodeError, TypeError):
            pass

    return render_template(
        'ai_prediction/report.html',
        pred=pred,
        report=report_data,
        image_analysis=image_analysis,
        page_title=f'AI Report — {pred["project_name"]}',
        page_subtitle='Parametric Construction Forecast Report'
    )


@bp.route('/history', methods=['GET'])
@login_required
@permission_required('ai_prediction', 'view')
def history():
    """List all prediction reports."""
    user_id = session.get('user_id')
    role = session.get('role', '')

    # Admins and PMs see all; others see own
    if role in ('Admin', 'Project Manager'):
        preds = query_all(
            """SELECT cp.id, cp.project_name, cp.project_type, cp.current_progress,
                      cp.estimated_budget, cp.currency, cp.created_at,
                      u.full_name AS created_by_name
               FROM construction_predictions cp
               LEFT JOIN users u ON cp.user_id = u.id
               ORDER BY cp.created_at DESC""")
    else:
        preds = query_all(
            """SELECT cp.id, cp.project_name, cp.project_type, cp.current_progress,
                      cp.estimated_budget, cp.currency, cp.created_at,
                      u.full_name AS created_by_name
               FROM construction_predictions cp
               LEFT JOIN users u ON cp.user_id = u.id
               WHERE cp.user_id = %s
               ORDER BY cp.created_at DESC""",
            (user_id,))

    return render_template(
        'ai_prediction/history.html',
        preds=preds,
        page_title='Prediction History',
        page_subtitle='All AI Construction Forecast Reports'
    )


@bp.route('/<int:pred_id>/delete', methods=['POST'])
@login_required
@permission_required('ai_prediction', 'delete')
def delete(pred_id):
    """Delete a prediction report (creator or Admin)."""
    pred = query_one("SELECT id, user_id, image_filename FROM construction_predictions WHERE id = %s", (pred_id,))
    if not pred:
        abort(404)

    user_id = session.get('user_id')
    role = session.get('role', '')
    if pred['user_id'] != user_id and role != 'Admin':
        flash('You can only delete your own predictions.', 'danger')
        return redirect(url_for('ai_prediction.history'))

    # Remove image file if exists
    if pred.get('image_filename'):
        try:
            img_path = os.path.join(current_app.root_path, 'static', 'uploads', 'site_images', pred['image_filename'])
            if os.path.exists(img_path):
                os.remove(img_path)
        except OSError:
            pass

    execute_query("DELETE FROM construction_predictions WHERE id = %s", (pred_id,))
    flash('Prediction report deleted.', 'success')
    return redirect(url_for('ai_prediction.history'))
