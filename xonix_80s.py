"""
Xonix (80s-style) - Python implementation using pygame

Features:
- Retro Xonix gameplay: move along the filled border, dive into empty area to draw trails
- When you close a trail, the enclosed area not occupied by enemies becomes filled
- Enemies (bouncers) move inside empty area and can kill the player if they touch the trail
- Score, lives, simple waves/difficulty

Instructions:
- Requires: pygame (pip install pygame)
- Run: python xonix_80s.py

This file is intentionally commented heavily: block comments describe sections and
there are inline comments for key lines to make the code clear and educational.

Created as an educational, retro-feel implementation — not an exact arcade-perfect clone,
but faithful to the mechanics and spirit of early '80s Xonix.
"""

import pygame
import sys
import random
from collections import deque

# ---------------------------
# Configuration / Constants
# ---------------------------
# Screen and grid sizes - we use a grid to represent filled vs empty tiles (classic approach)
CELL_SIZE = 12                     # Size (px) of one grid cell
GRID_W = 64                        # Number of cells horizontally
GRID_H = 40                        # Number of cells vertically
SCREEN_W = CELL_SIZE * GRID_W      # Pixel width of the window
SCREEN_H = CELL_SIZE * GRID_H      # Pixel height of the window
FPS = 60                           # Game frames per second

# Colors (RGB tuples) - retro palette
COLOR_BG = (10, 10, 30)            # Deep background color
COLOR_FILLED = (20, 160, 140)      # Filled territory color (cyan-green)
COLOR_EMPTY = (40, 40, 80)         # Empty unclaimed area color (darker blue)
COLOR_TRAIL = (255, 220, 80)       # Player trail color (yellow)
COLOR_PLAYER = (255, 255, 255)     # Player color (white)
COLOR_ENEMY = (220, 60, 60)        # Enemy color (red)
COLOR_TEXT = (240, 240, 240)       # UI text color

# Gameplay tuning values
START_LIVES = 3                    # Initial lives
ENEMY_COUNT = 3                    # Starting number of enemies
TRAIL_SPEED = 4                    # Player speed while drawing (cells per second)
BORDER_SPEED = 6                   # Speed while traveling on border (cells per second)
CAPTURE_BONUS = 10                 # Score multiplier base for captured area

# ---------------------------
# Utility functions
# ---------------------------

def clamp(v, a, b):
    """Clamp v to range [a,b]."""
    return max(a, min(b, v))

# ---------------------------
# Grid and territory logic
# ---------------------------

# Cell states for the grid -- simple integers which are easy to visualize
CELL_FILLED = 1      # Already captured territory / border area
CELL_EMPTY = 0       # Unclaimed area where enemies move
CELL_TRAIL = 2       # Temporary trail left by the player while crossing empty


def make_initial_grid():
    """Create the starting grid. Fill a border around the map to give the player a starting "safe" area.
    Returns a 2D list of integers (GRID_H x GRID_W).
    """
    grid = [[CELL_EMPTY for _ in range(GRID_W)] for _ in range(GRID_H)]

    # Fill the outer border cells to make the perimeter 'safe' zone the player walks on.
    for x in range(GRID_W):
        grid[0][x] = CELL_FILLED                   # Top row
        grid[GRID_H - 1][x] = CELL_FILLED         # Bottom row
    for y in range(GRID_H):
        grid[y][0] = CELL_FILLED                  # Left column
        grid[y][GRID_W - 1] = CELL_FILLED         # Right column

    # Add a few random inner blobs as starting filled territory for visual variety.
    for _ in range(6):
        cx = random.randint(3, GRID_W - 4)
        cy = random.randint(3, GRID_H - 4)
        r = random.randint(1, 3)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                x, y = cx + dx, cy + dy
                if 0 < x < GRID_W - 1 and 0 < y < GRID_H - 1:
                    grid[y][x] = CELL_FILLED

    return grid


def flood_fill_from_enemies(grid, enemies):
    """Mark all cells reachable from enemies as 'unsafe' using BFS from enemy positions.

    This function returns a boolean 2D array 'reachable' where reachable[y][x] is True
    if an enemy can reach that cell without crossing filled territory. We only traverse
    cells that are CELL_EMPTY (not CELL_FILLED or CELL_TRAIL).
    """
    reachable = [[False for _ in range(GRID_W)] for _ in range(GRID_H)]
    q = deque()

    # Start BFS from each enemy's grid cell
    for ex, ey in enemies:
        gx, gy = int(ex), int(ey)
        if 0 <= gx < GRID_W and 0 <= gy < GRID_H and grid[gy][gx] == CELL_EMPTY:
            reachable[gy][gx] = True
            q.append((gx, gy))

    # 4-directional flood fill
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < GRID_W and 0 <= ny < GRID_H and not reachable[ny][nx]:
                if grid[ny][nx] == CELL_EMPTY:  # Only traverse empty cells
                    reachable[ny][nx] = True
                    q.append((nx, ny))

    return reachable


def capture_enclosed_areas(grid, enemies):
    """After the player closes a trail, compute which empty cells should be converted to FILLED.

    We compute reachable area from enemies; any empty cell not reachable is enclosed and
    therefore becomes filled (captured). Also clears TEMP TRAIL cells.

    Returns the number of newly filled cells (for scoring).
    """
    # Gather enemy positions in grid coordinates
    enemy_cells = [(int(ex), int(ey)) for ex, ey in enemies]

    # Get reachable map
    reachable = flood_fill_from_enemies(grid, enemy_cells)

    newly_filled = 0
    for y in range(GRID_H):
        for x in range(GRID_W):
            if grid[y][x] == CELL_EMPTY or grid[y][x] == CELL_TRAIL:
                # If not reachable by any enemy, it is enclosed and becomes FILLED
                if not reachable[y][x]:
                    grid[y][x] = CELL_FILLED
                    newly_filled += 1
                else:
                    # If it's reachable and it was a trail, revert to empty
                    if grid[y][x] == CELL_TRAIL:
                        grid[y][x] = CELL_EMPTY

    # After filling, any remaining CELL_TRAIL (edge case) should become FILLED -> clear them
    for y in range(GRID_H):
        for x in range(GRID_W):
            if grid[y][x] == CELL_TRAIL:
                grid[y][x] = CELL_FILLED
                newly_filled += 1

    return newly_filled


# ---------------------------
# Player and enemy classes
# ---------------------------

class Player:
    """Represents the player position and movement on the grid.

    The player has a continuous position (float) but primarily moves in grid cell steps.
    """

    def __init__(self, grid):
        # Start on a filled border cell near top-left
        self.grid = grid
        self.x = 1.0            # float x position in grid coords
        self.y = 1.0            # float y position in grid coords
        self.dir = (0, 0)       # current movement direction as grid delta (dx,dy)
        self.drawing = False    # whether the player is currently drawing a trail
        self.lives = START_LIVES
        self.score = 0

    def grid_pos(self):
        """Return integer grid coordinates for the player's position."""
        return int(round(self.x)), int(round(self.y))

    def update(self, dt, keys):
        """Update player position.

        dt: elapsed seconds since last frame
        keys: pressed keys set
        """
        # Determine requested direction from arrow keys or WASD
        rx, ry = 0, 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            rx = -1
        elif keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            rx = 1
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            ry = -1
        elif keys[pygame.K_DOWN] or keys[pygame.K_s]:
            ry = 1

        # Prioritize horizontal/vertical movement (no diagonal travel allowed in classic Xonix)
        if rx != 0:
            ry = 0

        # Current integer cell under the player
        gx, gy = int(self.x), int(self.y)

        # Edge-check: are we on a FILLED cell? If yes, speed = BORDER_SPEED; else we're in empty area
        on_filled = (self.grid[gy][gx] == CELL_FILLED)
        speed = BORDER_SPEED if on_filled else TRAIL_SPEED

        # If player is moving into empty area from filled => start drawing (trail)
        if on_filled and (rx != 0 or ry != 0):
            # Look ahead cell
            nx, ny = gx + rx, gy + ry
            if 0 <= nx < GRID_W and 0 <= ny < GRID_H and self.grid[ny][nx] == CELL_EMPTY:
                self.drawing = True

        # Apply movement in continuous space
        if rx != 0 or ry != 0:
            self.dir = (rx, ry)
            self.x += rx * speed * dt
            self.y += ry * speed * dt
        else:
            # No requested movement; do not drift
            self.dir = (0, 0)

        # Clamp to grid boundaries
        self.x = clamp(self.x, 0, GRID_W - 1)
        self.y = clamp(self.y, 0, GRID_H - 1)

        # Track trail when in empty
        gx2, gy2 = int(round(self.x)), int(round(self.y))
        if self.grid[gy2][gx2] == CELL_EMPTY:
            # Set the current grid cell to TRAIL
            self.grid[gy2][gx2] = CELL_TRAIL
        elif self.grid[gy2][gx2] == CELL_FILLED:
            # If we moved back onto filled while drawing, finalize capture
            if self.drawing:
                self.drawing = False
                # capture: handled externally by game manager

    def reset_position(self):
        """Respawn player on a random filled border cell.

        Player returns to a safe filled cell; trail is lost when player dies.
        """
        # Find a filled cell at the perimeter to respawn
        periphery = []
        for x in range(GRID_W):
            if self.grid[0][x] == CELL_FILLED:
                periphery.append((x, 0))
            if self.grid[GRID_H - 1][x] == CELL_FILLED:
                periphery.append((x, GRID_H - 1))
        for y in range(GRID_H):
            if self.grid[y][0] == CELL_FILLED:
                periphery.append((0, y))
            if self.grid[y][GRID_W - 1] == CELL_FILLED:
                periphery.append((GRID_W - 1, y))

        if periphery:
            rx, ry = random.choice(periphery)
            self.x, self.y = float(rx), float(ry)
        else:
            # fallback: top-left
            self.x, self.y = 1.0, 1.0


class Enemy:
    """Simple bouncing enemy that moves within empty area.

    Enemies have a continuous position and vector velocity. They bounce off filled cells
    by reflecting their velocity when encountering blocked grid cells.
    """

    def __init__(self, grid):
        # Place enemy in an empty cell somewhere not inside filled area
        self.grid = grid
        while True:
            gx = random.randint(1, GRID_W - 2)
            gy = random.randint(1, GRID_H - 2)
            if grid[gy][gx] == CELL_EMPTY:
                break
        # Continuous position
        self.x = float(gx) + 0.5
        self.y = float(gy) + 0.5
        # Speed and direction
        angle = random.random() * 2 * 3.14159
        self.vx = 0.5 * (random.uniform(1.0, 2.0)) * math.cos(angle)
        self.vy = 0.5 * (random.uniform(1.0, 2.0)) * math.sin(angle)
        # Collision size (radius) in cells
        self.radius = 0.4

    def update(self, dt):
        """Move the enemy and bounce off filled cells using coarse grid collisions."""
        # Proposed next position
        nx = self.x + self.vx * dt
        ny = self.y + self.vy * dt

        # Convert to grid coords to check collisions
        if not (0 <= int(nx) < GRID_W and 0 <= int(ny) < GRID_H):
            # Out of bounds reflection
            if nx < 0 or nx >= GRID_W:
                self.vx = -self.vx
            if ny < 0 or ny >= GRID_H:
                self.vy = -self.vy
            nx = clamp(nx, 0, GRID_W - 1)
            ny = clamp(ny, 0, GRID_H - 1)

        # If target cell is FILLED then reflect appropriate velocity component
        if self.grid[int(ny)][int(nx)] == CELL_FILLED:
            # Check separately horizontal & vertical collisions
            if self.grid[int(self.y)][int(nx)] == CELL_FILLED:
                self.vx = -self.vx
            if self.grid[int(ny)][int(self.x)] == CELL_FILLED:
                self.vy = -self.vy
            # small jitter to attempt to move away
            nx = self.x + self.vx * dt
            ny = self.y + self.vy * dt

        # Apply new position
        self.x = nx
        self.y = ny

    def cell(self):
        """Return the integer cell this enemy occupies."""
        return int(self.x), int(self.y)


# ---------------------------
# Game manager and main loop
# ---------------------------
import math


def run_game():
    """Main entry point: initializes pygame, game state, then enters the game loop."""
    # Initialize pygame and create window
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption('Xonix - Retro 80s Python Edition')
    clock = pygame.time.Clock()

    # Font for UI
    font = pygame.font.SysFont('Consolas', 16)

    # Game grid and actors
    grid = make_initial_grid()
    player = Player(grid)
    enemies = [Enemy(grid) for _ in range(ENEMY_COUNT)]

    # Timers and flags
    running = True
    paused = False

    # For score and progression
    level = 1

    # Main loop
    while running:
        dt = clock.tick(FPS) / 1000.0  # seconds since last frame

        # ----- Event handling -----
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if event.key == pygame.K_p:
                    paused = not paused

        if paused:
            # Draw pause overlay
            screen.fill(COLOR_BG)
            pause_text = font.render('PAUSED - Press P to resume', True, COLOR_TEXT)
            screen.blit(pause_text, (20, 20))
            pygame.display.flip()
            continue

        # ----- Input state -----
        keys = pygame.key.get_pressed()

        # ----- Update player -----
        player.update(dt, keys)

        # Check if player returned to filled while drawing -> capture
        gx, gy = player.grid_pos()
        if not player.drawing and grid[gy][gx] == CELL_FILLED:
            # If there are any TRAIL cells, finalize capture
            has_trail = any(grid[y][x] == CELL_TRAIL for y in range(GRID_H) for x in range(GRID_W))
            if has_trail:
                # Perform capture and scoring
                newly = capture_enclosed_areas(grid, [e.cell() for e in enemies])
                if newly > 0:
                    # Score awarding: more area captured -> more points
                    score_gain = newly * CAPTURE_BONUS
                    player.score += score_gain

        # ----- Update enemies -----
        for e in enemies:
            e.update(dt)

        # ----- Collision checks -----
        # 1) Enemy touching player's trail -> player loses life and trail is cleared
        trail_hit = False
        for e in enemies:
            ex_cell, ey_cell = e.cell()
            # Check 3x3 neighborhood for trail touching
            for yy in range(max(0, ey_cell - 1), min(GRID_H, ey_cell + 2)):
                for xx in range(max(0, ex_cell - 1), min(GRID_W, ex_cell + 2)):
                    if grid[yy][xx] == CELL_TRAIL:
                        trail_hit = True
                        break
                if trail_hit:
                    break
            if trail_hit:
                break

        if trail_hit:
            # Player loses life, clear all TRAIL cells back to EMPTY
            player.lives -= 1
            for y in range(GRID_H):
                for x in range(GRID_W):
                    if grid[y][x] == CELL_TRAIL:
                        grid[y][x] = CELL_EMPTY
            player.reset_position()
            # If lives exhausted -> game over
            if player.lives <= 0:
                running = False
                break

        # 2) Enemy hitting the player directly (same cell) -> life lost
        for e in enemies:
            if e.cell() == player.grid_pos():
                player.lives -= 1
                player.reset_position()
                for y in range(GRID_H):
                    for x in range(GRID_W):
                        if grid[y][x] == CELL_TRAIL:
                            grid[y][x] = CELL_EMPTY
                if player.lives <= 0:
                    running = False
                break

        # ----- Victory / progression condition -----
        # If player has filled more than e.g. 70% territory, win level and increase difficulty
        filled_cells = sum(1 for y in range(GRID_H) for x in range(GRID_W) if grid[y][x] == CELL_FILLED)
        total_cells = GRID_W * GRID_H
        filled_ratio = filled_cells / total_cells
        if filled_ratio >= 0.70:
            # Advance level: add an enemy and slightly increase their speed by recreating them
            level += 1
            player.score += 1000  # level-up bonus
            enemies.append(Enemy(grid))
            # make a small percentage of empty into filled to keep playing
            for _ in range(30):
                x = random.randint(1, GRID_W - 2)
                y = random.randint(1, GRID_H - 2)
                if grid[y][x] == CELL_EMPTY:
                    grid[y][x] = CELL_FILLED

        # ----- Rendering -----
        # Draw background
        screen.fill(COLOR_BG)

        # Draw grid cells as rectangles
        for y in range(GRID_H):
            for x in range(GRID_W):
                cell = grid[y][x]
                rect = pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                if cell == CELL_FILLED:
                    pygame.draw.rect(screen, COLOR_FILLED, rect)
                elif cell == CELL_EMPTY:
                    pygame.draw.rect(screen, COLOR_EMPTY, rect)
                elif cell == CELL_TRAIL:
                    pygame.draw.rect(screen, COLOR_TRAIL, rect)

        # Draw enemies as circles
        for e in enemies:
            ex = int(e.x * CELL_SIZE)
            ey = int(e.y * CELL_SIZE)
            pygame.draw.circle(screen, COLOR_ENEMY, (ex, ey), CELL_SIZE // 2)

        # Draw player as a square
        px = int(player.x * CELL_SIZE)
        py = int(player.y * CELL_SIZE)
        pr = CELL_SIZE // 2
        pygame.draw.rect(screen, COLOR_PLAYER, pygame.Rect(px - pr, py - pr, CELL_SIZE, CELL_SIZE))

        # Draw UI text
        ui = font.render(f'Score: {player.score}   Lives: {player.lives}   Level: {level}   Filled: {int(filled_ratio*100)}%', True, COLOR_TEXT)
        screen.blit(ui, (10, SCREEN_H - 24))

        # Flip display
        pygame.display.flip()

    # Game over screen
    screen.fill(COLOR_BG)
    go_text = font.render(f'GAME OVER   Score: {player.score}', True, COLOR_TEXT)
    screen.blit(go_text, (SCREEN_W // 2 - go_text.get_width() // 2, SCREEN_H // 2 - 8))
    pygame.display.flip()

    # Wait for a short period before quitting so the player can see score
    pygame.time.wait(2000)
    pygame.quit()
    sys.exit()


if __name__ == '__main__':
    run_game()
