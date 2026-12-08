from flask import Blueprint, request, jsonify
import random
from db import get_connection, release_connection
from boards import BOARDS

games_bp = Blueprint('games', __name__)

_VALID_0HH1  = {4, 6, 8, 10}
_VALID_0HN0  = {4, 5}
_VALID_NERDLE = {6, 8, 10}
_VALID_KENKEN = {4, 5}
_VALID_BUSCA_MIEL = {3, 4, 5}

def generate_kenken(size, seed_val):
    """Generador procedural determinista de KenKen basado en Latin Squares."""
    rng = random.Random(seed_val)
    
    # 1. Generar Latin Square base
    base = list(range(1, size + 1))
    grid = []
    for i in range(size):
        grid.append(base[i:] + base[:i])
    
    # Mezclar filas
    rows = list(range(size))
    rng.shuffle(rows)
    grid = [grid[r] for r in rows]
    
    # Mezclar columnas
    cols = list(range(size))
    rng.shuffle(cols)
    new_grid = []
    for r in range(size):
        new_row = [grid[r][c] for c in cols]
        new_grid.append(new_row)
    grid = new_grid
    
    # 2. Agrupar celdas en jaulas (cages) usando BFS/DFS aleatorio
    cells = []
    for r in range(size):
        for c in range(size):
            cells.append((r, c))
            
    visited = set()
    cages = []
    
    def get_neighbors(r, c):
        res = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr < size and 0 <= nc < size:
                res.append((nr, nc))
        return res
        
    cage_id = 0
    for r in range(size):
        for c in range(size):
            if (r, c) in visited:
                continue
                
            cage_cells = [(r, c)]
            visited.add((r, c))
            
            # Tamaño de jaula: 1 a 3 celdas (para mantenerlo divertido)
            target_size = rng.choice([1, 2, 2, 3, 3])
            
            attempts = 0
            while len(cage_cells) < target_size and attempts < 10:
                attempts += 1
                ref_cell = rng.choice(cage_cells)
                neighbors = get_neighbors(*ref_cell)
                unvisited = [n for n in neighbors if n not in visited]
                if unvisited:
                    next_cell = rng.choice(unvisited)
                    cage_cells.append(next_cell)
                    visited.add(next_cell)
            
            # Calcular operador y valor objetivo
            cage_vals = [grid[cr][cc] for cr, cc in cage_cells]
            if len(cage_cells) == 1:
                op = ''
                target = cage_vals[0]
            elif len(cage_cells) == 2:
                v1, v2 = cage_vals
                ops = ['+', '*']
                if abs(v1 - v2) > 0:
                    ops.append('-')
                if v1 % v2 == 0 or v2 % v1 == 0:
                    ops.append('/')
                
                op = rng.choice(ops)
                if op == '+':
                    target = v1 + v2
                elif op == '*':
                    target = v1 * v2
                elif op == '-':
                    target = abs(v1 - v2)
                elif op == '/':
                    target = max(v1, v2) // min(v1, v2)
            else:
                op = rng.choice(['+', '*'])
                if op == '+':
                    target = sum(cage_vals)
                else:
                    prod = 1
                    for val in cage_vals:
                        prod *= val
                    target = prod
                    
            cages.append({
                'id': cage_id,
                'cells': cage_cells,
                'op': op,
                'target': int(target)
            })
            cage_id += 1
            
    return {
        'size': size,
        'cages': cages,
        'solution': grid
    }


_HEX_DIRECTIONS = ((1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1))


def _is_busca_miel_solvable(cells_map):
    """Verifica que el panal tenga inicio trivial y solución única por lógica."""
    has_trivial_start = False
    for (q, r), cell in cells_map.items():
        nb_count = sum(1 for dq, dr in _HEX_DIRECTIONS if (q + dq, r + dr) in cells_map)
        if cell['value'] == 0 or cell['value'] == nb_count:
            has_trivial_start = True
            break
    if not has_trivial_start:
        return False

    state = {coord: 0 for coord in cells_map}
    progress = True
    while progress:
        progress = False
        for (q, r), cell in cells_map.items():
            unknown = []
            known_honey = 0
            for dq, dr in _HEX_DIRECTIONS:
                nb = (q + dq, r + dr)
                if nb not in cells_map:
                    continue
                if state[nb] == 0:
                    unknown.append(nb)
                elif state[nb] == 1:
                    known_honey += 1

            if not unknown:
                continue

            remaining = cell['value'] - known_honey
            if remaining == len(unknown):
                for nb in unknown:
                    state[nb] = 1
                progress = True
            elif remaining == 0:
                for nb in unknown:
                    state[nb] = -1
                progress = True

    return all(val != 0 for val in state.values())


def generate_busca_miel(size, seed_val):
    """Generador procedural determinista de Busca Miel para el reto diario."""
    rng = random.Random(seed_val)
    radius = size - 1
    coords = [
        (q, r)
        for r in range(-radius, radius + 1)
        for q in range(max(-radius, -r - radius), min(radius, -r + radius) + 1)
    ]

    last_valid_board = None
    for _ in range(300):
        cells_map = {}
        total_honey = 0
        for q, r in coords:
            has_honey = rng.random() < 0.42
            if has_honey:
                total_honey += 1
            cells_map[(q, r)] = {'q': q, 'r': r, 'has_honey': has_honey, 'value': 0}

        if total_honey == 0:
            continue

        for (q, r), cell in cells_map.items():
            cell['value'] = sum(
                1 for dq, dr in _HEX_DIRECTIONS
                if (q + dq, r + dr) in cells_map and cells_map[(q + dq, r + dr)]['has_honey']
            )

        last_valid_board = {
            'size': size,
            'total_honey': total_honey,
            'cells': [cells_map[coord] for coord in coords]
        }

        if _is_busca_miel_solvable(cells_map):
            return last_valid_board

    if last_valid_board is not None:
        return last_valid_board

    # Fallback determinista garantizado si todos los intentos tuvieran 0 celdas con miel
    cells_map = {
        (q, r): {'q': q, 'r': r, 'has_honey': (i == 0), 'value': 0}
        for i, (q, r) in enumerate(coords)
    }
    for (q, r), cell in cells_map.items():
        cell['value'] = sum(
            1 for dq, dr in _HEX_DIRECTIONS
            if (q + dq, r + dr) in cells_map and cells_map[(q + dq, r + dr)]['has_honey']
        )
    return {
        'size': size,
        'total_honey': 1,
        'cells': [cells_map[coord] for coord in coords]
    }

@games_bp.route('/kenken/play', methods=['POST'])
def get_cond_ini_kenken():
    n = request.json.get('n')
    if n not in _VALID_KENKEN:
        return jsonify({'error': 'Tamaño inválido'}), 400
    seed = random.randint(0, 1000000)
    return jsonify(generate_kenken(n, seed))

@games_bp.route('/0h_h1/play', methods=['POST'])
def get_cond_ini():
    n = request.json.get('n')
    if n not in _VALID_0HH1:
        return jsonify({'error': 'Tamaño inválido'}), 400
    boards = BOARDS[f'aleatorios{n}']
    return jsonify({'matrix': boards[random.randint(0, len(boards) - 1)]})

@games_bp.route('/0h_n0/play', methods=['POST'])
def get_cond_ini_0h_n0():
    n = request.json.get('n')
    if n not in _VALID_0HN0:
        return jsonify({'error': 'Tamaño inválido'}), 400
    boards = BOARDS[f'ohno{n}']
    return jsonify({'matrix': boards[random.randint(0, len(boards) - 1)]})

@games_bp.route('/nerdle/play', methods=['POST'])
def get_cond_ini_nerdle():
    n = request.json.get('n')
    if n not in _VALID_NERDLE:
        return jsonify({'error': 'Tamaño inválido'}), 400
    boards = BOARDS[f'igualdades{n}']
    return jsonify({'equalities': boards[random.randint(0, len(boards) - 1)]})

@games_bp.route('/busca_miel/play', methods=['POST'])
def get_cond_ini_busca_miel():
    n = request.json.get('n')
    if n not in _VALID_BUSCA_MIEL:
        return jsonify({'error': 'Tamaño inválido'}), 400
    seed = random.randint(0, 1000000)
    return jsonify(generate_busca_miel(n, seed))

@games_bp.route('/leaderboard/submit', methods=['POST'])
def update_leaderboard():
    better = False
    user_id = request.json['userid']
    board = request.json['game']
    record_raw = request.json['record']
    group_id = request.json.get('group_id') or 'default'

    count_games = ['TContrareloj', 'TUnicolor', 'TBicolor', 'TProgresivo', 'TAleatorio']
    points_games = ['TCruzado', 'TKnight', 'NRD6', 'NRD8', 'NRD10']
    cell_games = ['TKnightTT']

    connection = get_connection()
    try:
        cursor = connection.cursor()

        if board in cell_games:
            record = int(record_raw)
            string_record = f'{record} celdas'
            is_better = lambda new, old: new > old
        elif board in count_games:
            record = int(record_raw)
            string_record = f'{record} tabs'
            is_better = lambda new, old: new > old
        elif board in points_games:
            record = float(record_raw)
            string_record = f'{round(record, 2)}'
            is_better = lambda new, old: new > old
        else:
            record = int(record_raw)
            string_record = f'{(record//6000):02}:{((record%6000)//100):02}.{(record%100):02}'
            is_better = lambda new, old: new < old

        cursor.execute("SELECT id, record FROM leaderboard WHERE userid = %s AND board = %s AND group_id = %s;", (user_id, board, group_id))
        prev_record = cursor.fetchone()

        if prev_record:
            lead_id = int(prev_record[0])
            prev_value = float(prev_record[1]) if board in points_games else int(prev_record[1])
            if is_better(record, prev_value):
                cursor.execute("UPDATE leaderboard SET record = %s, string_record = %s WHERE id = %s;", (record, string_record, lead_id))
                better = True
        else:
            cursor.execute("INSERT INTO leaderboard (board, userid, record, string_record, group_id) VALUES (%s, %s, %s, %s, %s);", (board, user_id, record, string_record, group_id))

        connection.commit()
    except Exception as e:
        connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
        release_connection(connection)
    return jsonify({'better': better})

@games_bp.route('/leaderboard/consult', methods=['POST'])
def get_leaderboard():
    user_id = request.json['userid']
    board = request.json['game']
    group_id = request.json.get('group_id') or 'default'
    desc = ['TContrareloj', 'TUnicolor', 'TBicolor', 'TProgresivo', 'TAleatorio', 'TCruzado', 'TKnight', 'NRD6', 'NRD8', 'NRD10', 'TKnightTT']
    order_type = "DESC" if board in desc else ""

    connection = get_connection()
    try:
        cursor = connection.cursor()

        query = f"""
            SELECT ROW_NUMBER() OVER (PARTITION BY l.board ORDER BY l.record {order_type}) AS position,
                   n.nickname, l.string_record, l.userid
            FROM leaderboard l
            JOIN nickname n ON l.userid = n.userid
            WHERE l.board = %s AND l.group_id = %s;
        """
        cursor.execute(query, (board, group_id))
        ranking = cursor.fetchall()

        query_2 = f"""
            SELECT * FROM (
                SELECT ROW_NUMBER() OVER (PARTITION BY l.board ORDER BY l.record {order_type}) AS position,
                       n.nickname, l.string_record, l.userid
                FROM leaderboard l
                JOIN nickname n ON l.userid = n.userid
                WHERE l.board = %s AND l.group_id = %s
            ) t WHERE t.userid = %s
        """
        cursor.execute(query_2, (board, group_id, user_id))
        personal_ranking = cursor.fetchone()
    finally:
        cursor.close()
        release_connection(connection)

    if personal_ranking and personal_ranking[0] > 0:
        return jsonify({'ranking': ranking, 'personal_ranking': personal_ranking, 'count_records': len(ranking)})

    return jsonify({'ranking': ranking, 'personal_ranking': ['-', '-', '-', '-'], 'count_records': len(ranking)})
