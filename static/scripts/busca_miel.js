/* ==========================================================================
   Busca Miel — Tablero Hexagonal (Panal) + Puntos de extensión para tu lógica
   ========================================================================== */

const SVG_NS = 'http://www.w3.org/2000/svg';

// Direcciones axiales (q, r) de los 6 vecinos de un hexágono
const HEX_DIRECTIONS = [
    [1, 0],
    [1, -1],
    [0, -1],
    [-1, 0],
    [-1, 1],
    [0, 1]
];

const HEX_RADIUS = 38;       // Radio de espaciado de cada celda en unidades SVG
const HEX_DRAW_RADIUS = 35;  // Radio dibujado (deja un espacio uniforme entre celdas)

let n = 4;                   // Tamaño del lado del panal (por defecto 4 -> 37 celdas)
let boardCells = new Map();  // Mapa "q,r" -> objeto celda
let boardList = [];          // Lista plana de todas las celdas
let boardRows = [];          // Filas de arriba hacia abajo

let totalHoney = 0;          // Total de celdas con miel en el tablero actual
let solved = false;
let isLoading = false;
let timerInterval = null;
let centisecondsElapsed = 0;

const timerEl = document.getElementById('timer');
const svgEl = document.getElementById('honeycomb-board');
const honeyCounterEl = document.getElementById('honey-counter');
const overlay = document.getElementById('countdown-overlay');

document.addEventListener('DOMContentLoaded', () => {
    n = Number(document.body.dataset.n) || 4;
    if (typeof setupGameControls === 'function') {
        setupGameControls();
    }

    setupHudControls();
    buildHoneycombBoard(n);
    initGame();
});

/* --------------------------------------------------------------------------
   1. CONSTRUCCIÓN DEL TABLERO EN FORMA DE PANAL (SVG)
   -------------------------------------------------------------------------- */

/**
 * Construye un panal hexagonal regular de lado `sideSize` (radio R = sideSize - 1).
 * Ejemplos: sideSize=3 -> 19 celdas, sideSize=4 -> 37 celdas, sideSize=5 -> 61 celdas.
 */
function buildHoneycombBoard(sideSize) {
    svgEl.innerHTML = '';
    boardCells.clear();
    boardList = [];
    boardRows = [];

    createSvgDefs(svgEl);

    const R = sideSize - 1;
    const sqrt3 = Math.sqrt(3);

    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;

    // Recorrido fila por fila (r de -R a +R)
    let rowIdx = 0;
    for (let r = -R; r <= R; r++) {
        const qMin = Math.max(-R, -r - R);
        const qMax = Math.min(R, -r + R);
        const rowCells = [];

        let colIdx = 0;
        for (let q = qMin; q <= qMax; q++) {
            // Coordenadas cartesianas para hexágonos "pointy-top"
            const cx = HEX_RADIUS * sqrt3 * (q + r / 2);
            const cy = HEX_RADIUS * 1.5 * r;

            minX = Math.min(minX, cx - (HEX_RADIUS * sqrt3) / 2);
            maxX = Math.max(maxX, cx + (HEX_RADIUS * sqrt3) / 2);
            minY = Math.min(minY, cy - HEX_RADIUS);
            maxY = Math.max(maxY, cy + HEX_RADIUS);

            const cell = createHexCellElement(q, r, rowIdx, colIdx, cx, cy);
            svgEl.appendChild(cell.element);

            boardCells.set(cell.key, cell);
            boardList.push(cell);
            rowCells.push(cell);
            colIdx++;
        }

        boardRows.push(rowCells);
        rowIdx++;
    }

    const padding = 10;
    const width = maxX - minX + padding * 2;
    const height = maxY - minY + padding * 2;
    svgEl.setAttribute('viewBox', `${minX - padding} ${minY - padding} ${width} ${height}`);
}

/**
 * Crea los gradientes SVG reutilizados por las distintas clases de estado.
 */
function createSvgDefs(svg) {
    const defs = document.createElementNS(SVG_NS, 'defs');
    defs.innerHTML = `
        <linearGradient id="hex-grad-hidden" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#362254" stop-opacity="0.95" />
            <stop offset="100%" stop-color="#1f1233" stop-opacity="0.95" />
        </linearGradient>
        <linearGradient id="hex-grad-revealed" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#4d3210" stop-opacity="0.55" />
            <stop offset="100%" stop-color="#2b1b3d" stop-opacity="0.7" />
        </linearGradient>
        <linearGradient id="hex-grad-honey" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#ffd54f" />
            <stop offset="100%" stop-color="#ff9800" />
        </linearGradient>
        <linearGradient id="hex-grad-flagged" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#193b5c" stop-opacity="0.95" />
            <stop offset="100%" stop-color="#11223d" stop-opacity="0.95" />
        </linearGradient>
        <linearGradient id="hex-grad-bee" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#e13712" />
            <stop offset="100%" stop-color="#9e190c" />
        </linearGradient>
    `;
    svg.appendChild(defs);
}

/**
 * Calcula los 6 vértices de un hexágono pointy-top centrado en (cx, cy).
 */
function getHexPoints(cx, cy, radius) {
    const points = [];
    for (let i = 0; i < 6; i++) {
        const angleRad = (Math.PI / 180) * (60 * i - 30);
        const px = cx + radius * Math.cos(angleRad);
        const py = cy + radius * Math.sin(angleRad);
        points.push(`${px.toFixed(2)},${py.toFixed(2)}`);
    }
    return points.join(' ');
}

/**
 * Crea el nodo SVG <g class="hex-cell"> con su polígono, texto y eventos.
 */
function createHexCellElement(q, r, row, col, cx, cy) {
    const key = `${q},${r}`;
    const group = document.createElementNS(SVG_NS, 'g');
    group.classList.add('hex-cell');
    group.dataset.q = q;
    group.dataset.r = r;
    group.dataset.row = row;
    group.dataset.col = col;
    group.dataset.key = key;

    const polygon = document.createElementNS(SVG_NS, 'polygon');
    polygon.classList.add('hex-shape');
    polygon.setAttribute('points', getHexPoints(cx, cy, HEX_DRAW_RADIUS));

    const label = document.createElementNS(SVG_NS, 'text');
    label.classList.add('hex-label');
    label.setAttribute('x', cx.toFixed(2));
    label.setAttribute('y', cy.toFixed(2));
    label.setAttribute('font-size', (HEX_RADIUS * 0.65).toFixed(1));
    label.textContent = '';

    group.appendChild(polygon);
    group.appendChild(label);

    const cellObj = {
        q,
        r,
        row,
        col,
        key,
        cx,
        cy,
        element: group,
        polygon,
        label,
        // Estado del juego en cada celda ('none' | 'honey' | 'blocked')
        hasHoney: false,
        markState: 'none',
        value: 0
    };

    group.addEventListener('click', (event) => {
        onCellClick(cellObj, event);
    });

    group.addEventListener('contextmenu', (event) => {
        event.preventDefault();
        onCellRightClick(cellObj, event);
    });

    return cellObj;
}

/* --------------------------------------------------------------------------
   2. HELPERS DEL PANAL (COORDINACIÓN Y VISUALIZACIÓN)
   -------------------------------------------------------------------------- */

/**
 * Obtiene una celda usando coordenadas axiales (q, r), o null si está fuera del panal.
 */
function getCell(q, r) {
    return boardCells.get(`${q},${r}`) || null;
}

/**
 * Retorna un arreglo con las celdas vecinas válidas (hasta 6) alrededor de (q, r).
 */
function getNeighbors(q, r) {
    const neighbors = [];
    for (const [dq, dr] of HEX_DIRECTIONS) {
        const neighbor = getCell(q + dq, r + dr);
        if (neighbor) {
            neighbors.push(neighbor);
        }
    }
    return neighbors;
}

/**
 * Actualiza el texto y las clases visuales de una celda.
 * @param {Object} cell - Objeto celda obtenido de boardCells / getCell / getNeighbors
 * @param {Object} options
 * @param {string} [options.text=''] - Texto o emoji a mostrar dentro del hexágono
 * @param {string} [options.stateClass=''] - Clase de estado: 'hex-revealed' | 'hex-honey' | 'hex-flagged' | 'hex-bee' | ''
 * @param {number|null} [options.number=null] - Si es 1..6, aplica color .num-1 .. .num-6
 * @param {boolean} [options.locked=false] - Si true, deshabilita futuros clics en la celda
 */
function setCellVisual(cell, { text = '', stateClass = '', number = null, locked = false } = {}) {
    cell.element.classList.remove(
        'hex-revealed',
        'hex-honey',
        'hex-blocked',
        'hex-flagged',
        'hex-bee',
        'hex-selected',
        'hex-locked',
        'num-1', 'num-2', 'num-3', 'num-4', 'num-5', 'num-6'
    );

    if (stateClass) {
        cell.element.classList.add(stateClass);
    }
    if (number >= 1 && number <= 6) {
        cell.element.classList.add(`num-${number}`);
    }
    if (locked) {
        cell.element.classList.add('hex-locked');
    }

    cell.label.textContent = text;
}

/**
 * Restaura todas las celdas del panal a su estado visual inicial.
 */
function resetBoardVisuals() {
    for (const cell of boardList) {
        cell.hasHoney = false;
        cell.markState = 'none';
        cell.value = 0;
        cell.element.classList.remove('hex-shake');
        setCellVisual(cell, { text: '', stateClass: '' });
    }
}

function setupHudControls() {
    // Sin botones adicionales requeridos en el HUD
}

function startTimer() {
    if (timerInterval !== null) return;
    centisecondsElapsed = 0;
    updateTimerDisplay(centisecondsElapsed, timerEl);

    timerInterval = setInterval(() => {
        centisecondsElapsed++;
        updateTimerDisplay(centisecondsElapsed, timerEl);
    }, 10);
}

function stopTimer() {
    if (timerInterval !== null) {
        clearInterval(timerInterval);
        timerInterval = null;
    }
}

/* --------------------------------------------------------------------------
   3. LÓGICA DE BUSCA MIEL
   -------------------------------------------------------------------------- */

async function initGame() {
    solved = false;
    stopTimer();

    if (isDailyMode()) {
        const userId = localStorage.getItem('userId');
        if (!userId) {
            window.location.href = '/register?m=Para participar en el Reto Diario primero necesitas registrarte';
            return;
        }

        const rechargeBtn = document.getElementById('recharge');
        if (rechargeBtn) rechargeBtn.style.display = 'none';

        isLoading = true;
        try {
            const response = await fetch(`/api/daily?userid=${encodeURIComponent(userId)}`);
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            const data = await response.json();

            if (data.already_played) {
                showToast('Ya jugaste el reto diario de hoy', 'info');
                setTimeout(() => {
                    window.location.href = '/daily';
                }, 1000);
                return;
            }

            if (data.game_type !== 'busca_miel' || !data.board_data) {
                showToast('El reto diario de hoy no corresponde a Busca Miel', 'error');
                setTimeout(() => {
                    window.location.href = '/daily';
                }, 1200);
                return;
            }

            const boardData = data.board_data;
            if (boardData.size && Number(boardData.size) !== n) {
                n = Number(boardData.size);
                buildHoneycombBoard(n);
            }

            loadBoardFromData(boardData);
            isLoading = false;
        } catch (error) {
            console.error('Error fetching daily board:', error);
            isLoading = false;
            showToast('Error al cargar el reto diario', 'error');
            return;
        }
    } else {
        generateBoard();
    }

    showAllNumbers();
    updateHoneyCounter();

    if (overlay && typeof showAnimatedCountdown === 'function') {
        showAnimatedCountdown(
            overlay,
            'Marca en amarillo las celdas con miel según los números de sus vecinas',
            () => startTimer()
        );
    } else {
        startTimer();
    }
}

/**
 * Carga en el tablero SVG un panal pre-generado por el servidor (ej. reto diario).
 */
function loadBoardFromData(boardData) {
    resetBoardVisuals();
    let honeyCount = 0;

    for (const item of boardData.cells || []) {
        const cell = getCell(item.q, item.r);
        if (!cell) continue;
        cell.hasHoney = Boolean(item.has_honey);
        cell.value = Number(item.value) || 0;
        if (cell.hasHoney) honeyCount++;
    }

    totalHoney = typeof boardData.total_honey === 'number' ? boardData.total_honey : honeyCount;
}

/**
 * Genera aleatoriamente las celdas con miel (~42% por celda, cantidad total variable)
 * y garantiza que el tablero tenga solución única por deducción lógica.
 */
function generateBoard() {
    const honeyProbability = 0.42;
    const maxAttempts = 300;

    for (let attempt = 0; attempt < maxAttempts; attempt++) {
        resetBoardVisuals();

        let count = 0;
        for (const cell of boardList) {
            if (Math.random() < honeyProbability) {
                cell.hasHoney = true;
                count++;
            }
        }

        if (count === 0) continue;

        // Calcular para TODAS las celdas cuántas vecinas tienen miel
        for (const cell of boardList) {
            const neighbors = getNeighbors(cell.q, cell.r);
            cell.value = neighbors.filter(nb => nb.hasHoney).length;
        }

        if (isLogicallySolvable()) {
            totalHoney = count;
            return;
        }
    }

    totalHoney = boardList.filter(c => c.hasHoney).length;
}

/**
 * Simula el razonamiento lógico puro del jugador (sin adivinar).
 * Exige al menos una pista trivial de inicio (0 o todos los vecinos con miel)
 * y retorna true si todas las celdas quedan deducidas como miel o seguras.
 */
function isLogicallySolvable() {
    const hasTrivialStart = boardList.some(cell => {
        const nbCount = getNeighbors(cell.q, cell.r).length;
        return cell.value === 0 || cell.value === nbCount;
    });
    if (!hasTrivialStart) return false;

    const state = new Map();
    for (const cell of boardList) {
        state.set(cell.key, 0);
    }

    let progress = true;
    while (progress) {
        progress = false;

        for (const cell of boardList) {
            const neighbors = getNeighbors(cell.q, cell.r);
            const unknown = [];
            let knownHoney = 0;

            for (const nb of neighbors) {
                const s = state.get(nb.key);
                if (s === 0) unknown.push(nb);
                else if (s === 1) knownHoney++;
            }

            if (unknown.length === 0) continue;

            const remainingHoney = cell.value - knownHoney;

            if (remainingHoney === unknown.length) {
                for (const nb of unknown) {
                    state.set(nb.key, 1);
                }
                progress = true;
            } else if (remainingHoney === 0) {
                for (const nb of unknown) {
                    state.set(nb.key, -1);
                }
                progress = true;
            }
        }
    }

    for (const val of state.values()) {
        if (val === 0) return false;
    }
    return true;
}

/**
 * Muestra todos los números (0–6) desde el inicio en estado neutral.
 */
function showAllNumbers() {
    for (const cell of boardList) {
        setCellVisual(cell, {
            text: String(cell.value),
            stateClass: 'hex-revealed',
            number: cell.value
        });
    }
}

function applyCellMarkVisual(cell) {
    const stateClass =
        cell.markState === 'honey'
            ? 'hex-honey'
            : cell.markState === 'blocked'
                ? 'hex-blocked'
                : 'hex-revealed';

    setCellVisual(cell, {
        text: String(cell.value),
        stateClass
    });
}

/**
 * Clic izquierdo: alterna entre sin marcar -> miel (amarillo) -> bloqueada (descartada) -> sin marcar.
 */
function onCellClick(cell) {
    if (solved || isLoading) return;

    if (cell.markState === 'none') {
        cell.markState = 'honey';
    } else if (cell.markState === 'honey') {
        cell.markState = 'blocked';
    } else {
        cell.markState = 'none';
    }

    applyCellMarkVisual(cell);
    updateHoneyCounter();
    checkWin();
}

/**
 * Clic derecho: marca o desmarca directamente una celda como bloqueada (no tiene miel).
 */
function onCellRightClick(cell) {
    if (solved || isLoading) return;

    cell.markState = cell.markState === 'blocked' ? 'none' : 'blocked';
    applyCellMarkVisual(cell);
    updateHoneyCounter();
    checkWin();
}

function updateHoneyCounter() {
    const markedCount = boardList.filter(c => c.markState === 'honey').length;
    honeyCounterEl.textContent = `${markedCount} / ${totalHoney}`;
}

/**
 * Termina automáticamente la partida cuando todas las celdas marcadas como miel
 * coinciden exactamente con las que tienen miel.
 */
function checkWin() {
    if (solved) return;

    const allCorrect = boardList.every(c => (c.markState === 'honey') === c.hasHoney);
    if (!allCorrect) return;

    solved = true;
    stopTimer();
    for (const cell of boardList) {
        setCellVisual(cell, {
            text: String(cell.value),
            stateClass: cell.markState === 'honey' ? 'hex-honey' : 'hex-revealed',
            locked: true
        });
    }
    saveRecord();
}

/**
 * Guarda el tiempo en localStorage y lo envía al leaderboard del servidor.
 */
function saveRecord() {
    const isDaily = isDailyMode();
    const groupId = getGroupId();
    const submitUrl = isDaily ? '/api/daily/submit' : '/leaderboard/submit';
    const sizeLabel = n === 3 ? 'S' : n === 4 ? 'M' : 'L';

    fetch(submitUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            game: `BM${n}`,
            record: centisecondsElapsed,
            userid: localStorage.getItem('userId'),
            group_id: groupId
        })
    })
        .then(async response => {
            const data = await response.json();
            if (!response.ok || (isDaily && data.success === false)) {
                throw new Error(data.message || data.error || 'Error al guardar resultado');
            }
            return data;
        })
        .then(data => {
            if (isDaily) {
                if (data.consumed_freeze) {
                    showToast("¡Racha salvada con un Escudo de Racha! 🍺", "success");
                }
                if (data.earned_freeze) {
                    showToast("¡Ganaste un nuevo Escudo de Racha! 🏆", "success");
                }
                setTimeout(() => {
                    window.location.href = '/daily';
                }, data.consumed_freeze || data.earned_freeze ? 2000 : 1000);
            } else {
                const groupParam = groupId !== 'default' ? `&group_id=${encodeURIComponent(groupId)}` : '';
                window.location.href = `/leaderboard?game=BM${n}&name=Busca Miel - ${sizeLabel}&better=${data.better}&type=1&record=${centisecondsElapsed}${groupParam}`;
            }
        })
        .catch(error => {
            console.error('Error submitting score:', error);
            showToast(error.message || 'Error al guardar puntuación', 'error');
        });
}