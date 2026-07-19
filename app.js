// ============================================
// SETUP
// ============================================

const canvas = document.getElementById('gameCanvas');
const ctx = canvas.getContext('2d');

let currentKeys = new Set();  // Track multiple keys being pressed
let gameState = null;

// ============================================
// INPUT HANDLING
// ============================================

document.addEventListener('keydown', (event) => {
    const key = event.key.toLowerCase();
    
    // if (['w', 'a', 's', 'd'].includes(key)) {  // Only respond to WASD keys
        currentKeys.add(key);  // Add key to active set
        saveClientRequest(Array.from(currentKeys));  // Send array of active keys
        event.preventDefault(); // Prevent default browser behavior (like scrolling)
    }
// }
);

document.addEventListener('keyup', (event) => {
    const key = event.key.toLowerCase();
    // if (['w', 'a', 's', 'd'].includes(key)) {  // Only respond to WASD keys
        currentKeys.delete(key);  // Remove key from active set
        saveClientRequest(Array.from(currentKeys));  // Send array of active keys
        event.preventDefault(); // Prevent default browser behavior (like scrolling)
    }
// }
);

// ============================================
// JSON FILE COMMUNICATION
// ============================================

// Save key press to client_request.json
async function saveClientRequest(key) {
    try {
        const response = await fetch('client_request.json', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ key: key })
        });
    } catch (error) {
        console.error('Error writing client_request.json:', error);
    }
}

async function loadGameState() {
    try {
        const response = await fetch('session_state.json?t=' + Date.now());
        if (response.ok) {
            gameState = await response.json();
        }
    } catch (error) {
        console.error('Error reading session_state.json:', error);
    }
}

// ============================================
// RENDERING
// ============================================

function drawRegularPolygon(x, y, radius, sides, fill_color, fill_opacity = .5, border_color = 'black', border_thickness = 0, border_opacity = 1) {
  ctx.beginPath();
  if (sides < 2) {
    ctx.arc(x, y, radius, 0, Math.PI * 2);
  } else {
    for (let i = 0; i <= sides; i++) {
        const angle = (i * 2 * Math.PI) / sides;
        ctx.lineTo(x + radius * Math.cos(angle), y + radius * Math.sin(angle));
    }
  }
  ctx.closePath();

  ctx.fillStyle = fill_color;
  ctx.globalAlpha = fill_opacity;
  ctx.fill();

  ctx.strokeStyle = border_color;
  ctx.globalAlpha = border_opacity;
  ctx.lineWidth = border_thickness;
  if (border_thickness > 0) ctx.stroke();
  ctx.globalAlpha = 1; // Reset alpha to default
}

function render() {
    // Clear the canvas
    ctx.fillStyle = '#7f8c8d';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    
    if (!gameState || !gameState.mobs) {
        // Show loading message
        ctx.fillStyle = 'white';
        ctx.font = '24px Arial';
        ctx.textAlign = 'center';
        ctx.fillText('Waiting for player...', canvas.width / 2, canvas.height / 2);
        return;
    }
    
    for (const mob of Object.values(gameState.mobs)) {
        drawRegularPolygon(mob.position.x, mob.position.y, 
            mob.appearance.radius, mob.appearance.sides, 
            mob.appearance.fill_color, mob.appearance.fill_opacity, 
            mob.appearance.border_color, mob.appearance.border_thickness, mob.appearance.border_opacity);
    }
}

// ============================================
// GAME LOOP
// ============================================

async function gameLoop() {
    await loadGameState();
    render();
    requestAnimationFrame(gameLoop);
}

console.log('Game client started!');
gameLoop();
