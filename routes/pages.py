import os
import random
from flask import Blueprint, render_template, request, json, Response, current_app, redirect
from db import get_connection, release_connection
from babel.dates import format_date
from datetime import datetime, timedelta, timezone

pages_bp = Blueprint('pages', __name__)

def _clean_event_summary(summary, title):
    if not summary:
        return f"Encuentro de divulgación matemática de Math & Beer: {title}."
    if isinstance(summary, dict):
        return next(iter(summary.values()), f"Encuentro de divulgación matemática de Math & Beer: {title}.")
    if isinstance(summary, str):
        try:
            parsed = json.loads(summary)
            if isinstance(parsed, dict):
                return next(iter(parsed.values()), summary)
        except Exception:
            pass
        return summary
    return f"Encuentro de divulgación matemática de Math & Beer: {title}."

_REGLAS_CACHE = None

def _load_reglas():
    global _REGLAS_CACHE
    if _REGLAS_CACHE is None:
        with open("static/json/reglas.json", "r", encoding="utf-8") as f:
            _REGLAS_CACHE = json.load(f)[0]
    return _REGLAS_CACHE

@pages_bp.before_request
def redireccion_permanente():
    # Si el usuario entra por la URL de Render...
    if request.host == 'math-and-beer.onrender.com':
        # ...lo redirigimos al .com manteniendo la ruta en la que estaba
        return redirect('https://www.mathandbeer.com' + request.path , code=301)

@pages_bp.route('/sitemap.xml')
def sitemap():
    xml_content = render_template('sitemap.xml')
    return Response(xml_content, mimetype='text/xml')

@pages_bp.route('/robots.txt')
def robots_txt():
    return current_app.send_static_file('robots.txt')

@pages_bp.route('/manifest.json')
def manifest():
    return current_app.send_static_file('manifest.json')

@pages_bp.route('/sw.js')
def service_worker():
    response = current_app.send_static_file('sw.js')
    # Añadir header para indicar que es un archivo JS de Service Worker
    response.headers['Content-Type'] = 'application/javascript'
    return response

@pages_bp.route('/')
def page_about():
    with open("static/json/equipo.json", "r", encoding="utf-8") as f:
        equipo = json.load(f)

    with open("static/json/partners.json", "r", encoding="utf-8") as f:
        partners = json.load(f)

    fotos_dir = "static/images/fotos/thumbs"
    if os.path.isdir(fotos_dir):
        todas = [f for f in os.listdir(fotos_dir) if f.lower().endswith(('.webp'))]
        fotos = random.sample(todas, min(20, len(todas)))
    else:
        fotos = []

    connection = get_connection()
    testimonials = []
    fallback_testimonials = [
        {
            "name": "Laura C.",
            "rating": 5,
            "comment": "Vine sin saber qué esperar y me fui con ganas de volver. Nunca pensé que las matemáticas podían ser tan entretenidas y cercanas. ¡Completamente recomendado!",
            "info": "Asistente habitual · Bogotá"
        }
    ]

    try:
        cursor = connection.cursor()
        
        cursor.execute("SELECT *, ROW_NUMBER() OVER (ORDER BY date ASC) as row FROM events_view WHERE date < CURRENT_TIMESTAMP AT TIME ZONE 'America/Bogota' ORDER BY date ASC;")
        charlas = cursor.fetchall()
        columnas = [col[0] for col in cursor.description]

        grouped = {}
        for row in charlas:
            c = dict(zip(columnas, row))
            year = c["date"].year
            c["date"] = format_date(c["date"], format='full', locale='es')
            grouped.setdefault(int(year), []).append(c)

        cursor.execute("""
            SELECT id, city, title, date, speaker, place, summary, created_at, address, image
            FROM events_view WHERE date > CURRENT_TIMESTAMP AT TIME ZONE 'America/Bogota'
            ORDER BY date ASC
        """)

        result_db = cursor.fetchall()
        bogota_tz = timezone(timedelta(hours=-5))

        proxima = []
        for evento in result_db:  # O tu bucle habitual
            # Nos aseguramos de asignar la zona horaria si evento[3] no la tiene
            start_dt = evento[3] if evento[3].tzinfo else evento[3].replace(tzinfo=bogota_tz)
            end_dt = start_dt + timedelta(hours=2)
            
            # Lo mismo para la fecha de creación
            created_dt = evento[7] if evento[7].tzinfo else evento[7].replace(tzinfo=bogota_tz)

            proxima.append({
                "id": evento[0],
                "city": evento[1],
                "title": evento[2],
                "date": start_dt.isoformat(),
                "speaker": evento[4],
                "place": evento[5],
                "summary": evento[6],
                "description": _clean_event_summary(evento[6], evento[2]),
                "end_date": end_dt.isoformat(),
                "valid_from": created_dt.isoformat(),
                "address": evento[8],
                "image": f"static/images/charlas/{evento[9]}.webp" if evento[9] else "static/images/about/charla_2.jpg"
            })

        print("Próximas charlas:", proxima)
        # Buscar si hay una charla HOY
        try:
            cursor.execute("""
                SELECT id, title, city, place, date
                FROM events_view
                WHERE DATE(date) = (CURRENT_TIMESTAMP AT TIME ZONE 'America/Bogota')::date
                LIMIT 1;
            """)
            evento_hoy_row = cursor.fetchone()
            charla_hoy = None
            group_id_fecha = None
            if evento_hoy_row:
                charla_hoy = {
                    'id': evento_hoy_row[0],
                    'title': evento_hoy_row[1],
                    'city': evento_hoy_row[2],
                    'place': evento_hoy_row[3],
                    'hora': evento_hoy_row[4].strftime('%H:%M')
                }
                group_id_fecha = datetime.now().strftime('%Y%m%d')
        except Exception as e:
            print("Error query charla hoy:", e)
            connection.rollback()
            charla_hoy = None
            group_id_fecha = None

        # Fetch 3 random testimonials
        try:
            cursor.execute("""
                SELECT name, rating, comment, info
                FROM testimonials
                ORDER BY RANDOM()
                LIMIT 3;
            """)
            testimonials_rows = cursor.fetchall()
            for r in testimonials_rows:
                testimonials.append({
                    "name": r[0],
                    "rating": r[1],
                    "comment": r[2],
                    "info": r[3] if r[3] else ""
                })
        except Exception as db_err:
            print("Error query testimonials, using fallback:", db_err)
            connection.rollback()
            testimonials = []

        # Promedio real de personas por mes
        try:
            cursor.execute("""
                WITH monthly_talks AS (
                    SELECT DATE_TRUNC('month', "Fecha") AS mes, COUNT(*) AS cnt
                    FROM attendance
                    GROUP BY mes
                )

                SELECT ROUND(AVG(cnt))
                FROM monthly_talks;
            """)
            row_avg = cursor.fetchone()
            avg_asistentes = int(row_avg[0]) if row_avg and row_avg[0] else 40
            
        except Exception as avg_err:
            print("Error query avg asistentes, using fallback:", avg_err)
            connection.rollback()
            avg_asistentes = 40

        # Conteo de ciudades distintas
        try:
            cursor.execute("""
                SELECT COUNT(DISTINCT city)
                FROM events_view;
            """)
            row_cities = cursor.fetchone()
            n_ciudades = int(row_cities[0]) if row_cities and row_cities[0] else 2
        except Exception as cities_err:
            print("Error query distinct cities, using fallback:", cities_err)
            connection.rollback()
            n_ciudades = 2

    finally:
        cursor.close()
        release_connection(connection)

    if not testimonials:
        testimonials = fallback_testimonials

    n_anos = datetime.now().year - 2022
    proxima_json = json.dumps(proxima) if proxima else None
    return render_template(
        "index.html",
        charlas=grouped,
        miembros=equipo,
        partners=partners,
        n_charlas=len(charlas),
        proxima=proxima_json,
        proxima_eventos=proxima,
        n_anos=n_anos,
        testimonials=testimonials,
        fotos=fotos,
        avg_asistentes=avg_asistentes,
        n_ciudades=n_ciudades,
        charla_hoy=charla_hoy,
        group_id_fecha=group_id_fecha
    )

@pages_bp.route('/leaderboards')
def page_leaderboards():
    return render_template('leaderboards.html', records=10)

@pages_bp.route('/menu_games')
def page_menu():
    id = request.args.get('userid')
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT nickname FROM nickname WHERE userid = %s;", (id,))
        row = cursor.fetchone()
        name = row[0] if row else "Guest"
        
        # Buscar charla hoy
        cursor.execute("""
            SELECT id, title, city
            FROM events_view
            WHERE DATE(date) = (CURRENT_TIMESTAMP AT TIME ZONE 'America/Bogota')::date
            LIMIT 1;
        """)
        evento_hoy = cursor.fetchone()
        charla_hoy = {'id': evento_hoy[0], 'title': evento_hoy[1], 'city': evento_hoy[2]} if evento_hoy else None
        group_id_fecha = datetime.now().strftime('%Y%m%d') if evento_hoy else None
    finally:
        cursor.close()
        release_connection(connection)

    return render_template('menu.html', nickname=name, charla_hoy=charla_hoy, group_id_fecha=group_id_fecha)

@pages_bp.route('/forms')
def page_forms():
    return render_template('forms.html')

@pages_bp.route('/register')
def page_register():
    m = request.args.get('m')
    return render_template('register.html', m=m)

@pages_bp.route('/0h_h1')
def page_0hh1():
    n = request.args.get('n')
    return render_template('0h_h1.html', n=n, c=_load_reglas()["0h-h1"])

@pages_bp.route('/0h_h1_tt')
def page_0hh1_tt():
    return render_template('0h_h1_tt.html', c=_load_reglas()["0h-h1"])

@pages_bp.route('/tutorial_0h_h1')
def page_tutorial_0hh1():
    return render_template('tutorial_0h_h1.html')

@pages_bp.route('/knight')
def page_knight():
    return render_template('knight.html', c=_load_reglas()["knight"])

@pages_bp.route('/knight_tt')
def page_knight_tt():
    return render_template('knight_tt.html', c=_load_reglas()["knight_tt"])

@pages_bp.route('/secuenzo')
def page_secuenzo():
    n = int(request.args.get('n'))
    reglas = _load_reglas()
    return render_template('secuenzo.html', n=n, c=reglas["unicolor"] if n == 6 else reglas["bicolor"])

@pages_bp.route('/cuentamania')
def page_cuentamania():
    n = int(request.args.get('n'))
    return render_template('cuentamania.html', c=_load_reglas()["cuentamania"], n=n)

@pages_bp.route('/0h_n0')
def page_0h_n0():
    n = int(request.args.get('n'))
    return render_template('0h_n0.html', c=_load_reglas()["0h-n0"], n=n)

@pages_bp.route('/tutorial_0h_n0')
def page_tutorial_0h_n0():
    return render_template('tutorial_0h_n0.html')

@pages_bp.route('/nerdle')
def page_nerdle():
    n = int(request.args.get('n'))
    return render_template('nerdle.html', c=_load_reglas()["Nerdle"], n=n)

@pages_bp.route('/kenken')
def page_kenken():
    n = int(request.args.get('n'))
    return render_template('kenken.html', c=_load_reglas()["kenken"], n=n)

@pages_bp.route('/tutorial_kenken')
def page_tutorial_kenken():
    return render_template('tutorial_kenken.html')

@pages_bp.route('/busca_miel')
def page_busca_miel():
    n = request.args.get('n', default=4, type=int)
    if n not in (3, 4, 5, 6):
        n = 4
    reglas = _load_reglas()
    return render_template('busca_miel.html', c=reglas.get("busca_miel", {}), n=n)

@pages_bp.route('/leaderboard')
def page_leaderboard():
    game = request.args.get('game')
    name = request.args.get('name')
    types = int(request.args.get('type', 0))
    better = request.args.get('better') == 'true'
    record_val = request.args.get('record')

    if better:
        message = '¡Felicidades, superaste tu record!'
    elif types == 1:
        if record_val is None:
            message = '¡Sigue así, pronto harás un nuevo record!'
        else:    
            record = int(record_val)
            message = f'¡Hiciste un tiempo de {(record//6000):02}:{((record%6000)//100):02}.{(record%100):02}, sigue así!'
    elif types == 2:
        record = float(record_val)
        message = f'¡Hiciste {round(record, 2)} puntos, sigue así!'
    elif types == 3:
        record = int(record_val)
        message = f'¡Capturaste {record} celda{"s" if record != 1 else ""}!'
    else:
        record = int(record_val)
        message = f'¡Hiciste {record} tablero(s), sigue así!'

    return render_template('leaderboard.html', game=game, name=name, records=5, message=message, better=better)

@pages_bp.route('/profile')
def page_profile():
    return render_template('profile.html')

@pages_bp.route('/daily')
def page_daily():
    return render_template('daily.html')

@pages_bp.route('/institutions')
def page_empresas():
    return render_template('empresas.html')


