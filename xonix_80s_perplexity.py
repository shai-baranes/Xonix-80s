import pygame
import sys
import random
from collections import deque

# --- Game Config ---
WIDTH, HEIGHT = 800, 600
CELL_SIZE = 10
FPS = 60
PLAYER_SPEED = 1
ENEMY_SPEED = 0.4

# Colors
BLACK = (0, 0, 0)
BLUE = (0, 0, 200)
LIGHT_BLUE = (100, 100, 255)
RED = (220, 20, 60)
GREEN = (0, 200, 0)
WHITE = (255, 255, 255)
GRID_COLOR = (40, 40, 40)

# Levels configuration
LEVELS = [
    {"enemies": 3, "goal": 75},
    {"enemies": 4, "goal": 80},
    {"enemies": 5, "goal": 85}
]

# --- Helper Functions ---
def create_grid(cols, rows):
    return [[False for _ in range(rows)] for _ in range(cols)]

def flood_fill(grid, start_x, start_y):
    cols, rows = len(grid), len(grid[0])
    visited = set()
    q = deque()
    q.append((start_x, start_y))
    visited.add((start_x, start_y))
    while q:
        x, y = q.popleft()
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            nx, ny = x + dx, y + dy
            if 0 <= nx < cols and 0 <= ny < rows and not grid[nx][ny] and (nx, ny) not in visited:
                visited.add((nx, ny))
                q.append((nx, ny))
    return visited

def calculate_filled_percentage(grid):
    cols, rows = len(grid), len(grid[0])
    total = cols * rows
    filled = sum(sum(1 for y in range(rows) if grid[x][y]) for x in range(cols))
    return (filled / total) * 100

# --- Main Game ---
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Xonix - Arcade Edition")
    clock = pygame.time.Clock()

    ## Load sounds
    # snd_trail = pygame.mixer.Sound("trail_start.wav")
    # snd_fill = pygame.mixer.Sound("fill.wav")
    # snd_hit = pygame.mixer.Sound("hit.wav")
    # snd_win = pygame.mixer.Sound("win.wav")
    # snd_gameover = pygame.mixer.Sound("gameover.wav")

    cols, rows = WIDTH // CELL_SIZE, HEIGHT // CELL_SIZE
    font = pygame.font.SysFont(None, 28)

    level_idx = 0
    while level_idx < len(LEVELS):
        level = LEVELS[level_idx]
        grid = create_grid(cols, rows)
        for x in range(cols):
            grid[x][0] = grid[x][rows-1] = True
        for y in range(rows):
            grid[0][y] = grid[cols-1][y] = True

        player_x, player_y = cols // 2, 0
        dx, dy = 0, 0
        trail = []
        drawing = False
        game_over = False
        win = False
        paused_on_wall = True
        last_dir = (0, 0)

        enemies = []
        for _ in range(level["enemies"]):
            ex = random.randint(1, cols-2)
            ey = random.randint(1, rows-2)
            evx = random.choice([-ENEMY_SPEED, ENEMY_SPEED])
            evy = random.choice([-ENEMY_SPEED, ENEMY_SPEED])
            enemies.append([ex, ey, evx, evy])

        # --- Level Loop ---
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                elif not game_over:
                    if event.type == pygame.KEYDOWN:
                        if paused_on_wall:
                            paused_on_wall = False
                        if event.key == pygame.K_LEFT:
                            if drawing and last_dir == (1, 0):  # reverse direction check
                                # snd_gameover.play()  # TBD removed
                                game_over = True
                            dx, dy = -PLAYER_SPEED, 0
                            last_dir = (-1, 0)
                        elif event.key == pygame.K_RIGHT:
                            if drawing and last_dir == (-1, 0):
                                # snd_gameover.play()  # TBD removed
                                game_over = True
                            dx, dy = PLAYER_SPEED, 0
                            last_dir = (1, 0)
                        elif event.key == pygame.K_UP:
                            if drawing and last_dir == (0, 1):
                                # snd_gameover.play()  # TBD removed
                                game_over = True
                            dx, dy = 0, -PLAYER_SPEED
                            last_dir = (0, -1)
                        elif event.key == pygame.K_DOWN:
                            if drawing and last_dir == (0, -1):
                                # snd_gameover.play()  # TBD removed
                                game_over = True
                            dx, dy = 0, PLAYER_SPEED
                            last_dir = (0, 1)

            if not game_over and not paused_on_wall:
                # Move player
                player_x += dx
                player_y += dy
                player_x = max(0, min(cols-1, player_x))
                player_y = max(0, min(rows-1, player_y))

                # Enemy collision check
                for ex, ey, _, _ in enemies:
                    if int(ex) == player_x and int(ey) == player_y:
                        # snd_hit.play() # TBD removed
                        game_over = True

                # Trail logic
                if not grid[player_x][player_y]:
                    if not drawing:
                        # snd_trail.play()  # TBD removed
                        drawing = True
                        last_dir = (dx, dy)
                    if (player_x, player_y) not in trail:
                        trail.append((player_x, player_y))
                    # Enemy hits trail
                    for ex, ey, _, _ in enemies:
                        if (int(ex), int(ey)) in trail:
                            # snd_hit.play() # TBD removed
                            game_over = True
                else:
                    if drawing and trail:
                        # Close loop
                        drawing = False
                        for tx, ty in trail:
                            grid[tx][ty] = True

                        # Fill enclosed areas
                        visited = set()
                        for x in range(1, cols-1):
                            for y in range(1, rows-1):
                                if not grid[x][y] and (x, y) not in visited:
                                    area = flood_fill(grid, x, y)
                                    visited.update(area)
                                    has_enemy = any((int(ex), int(ey)) in area for ex, ey, _, _ in enemies)
                                    if not has_enemy:
                                        for ax, ay in area:
                                            grid[ax][ay] = True
                                        # snd_fill.play()  # TBD removed
                        trail.clear()

                        # Pause until input if landed on wall
                        paused_on_wall = True

                        # Check win
                        if calculate_filled_percentage(grid) >= level["goal"]:
                            # snd_win.play()  # TBD removed
                            win = True
                            game_over = True

                # Move enemies
                for enemy in enemies:
                    enemy[0] += enemy[2]
                    enemy[1] += enemy[3]
                    if grid[int(enemy[0] + enemy[2])][int(enemy[1])] or enemy[0] <= 0 or enemy[0] >= cols-1:
                        enemy[2] *= -1
                    if grid[int(enemy[0])][int(enemy[1] + enemy[3])] or enemy[1] <= 0 or enemy[1] >= rows-1:
                        enemy[3] *= -1

            # --- DRAW ---
            screen.fill(BLACK)
            # Grid lines
            for gx in range(0, WIDTH, CELL_SIZE):
                pygame.draw.line(screen, GRID_COLOR, (gx, 0), (gx, HEIGHT))
            for gy in range(0, HEIGHT, CELL_SIZE):
                pygame.draw.line(screen, GRID_COLOR, (0, gy), (WIDTH, gy))

            # Claimed area
            for x in range(cols):
                for y in range(rows):
                    if grid[x][y]:
                        pygame.draw.rect(screen, BLUE, (x*CELL_SIZE, y*CELL_SIZE, CELL_SIZE, CELL_SIZE))

            # Trail
            for tx, ty in trail:
                pygame.draw.rect(screen, LIGHT_BLUE, (tx*CELL_SIZE, ty*CELL_SIZE, CELL_SIZE, CELL_SIZE))

            # Enemies
            for ex, ey, _, _ in enemies:
                pygame.draw.rect(screen, RED, (int(ex)*CELL_SIZE, int(ey)*CELL_SIZE, CELL_SIZE, CELL_SIZE))

            # Player
            pygame.draw.rect(screen, GREEN, (player_x*CELL_SIZE, player_y*CELL_SIZE, CELL_SIZE, CELL_SIZE))

            # HUD
            percent = calculate_filled_percentage(grid)
            hud = font.render(f"Level {level_idx+1} | {percent:.1f}% / {level['goal']}%", True, WHITE)
            screen.blit(hud, (10, 10))

            if game_over:
                msg = "LEVEL COMPLETE!" if win else "GAME OVER"
                info = "Press SPACE for Next Level" if win else "Press ESC to Quit"
                msg_surf = font.render(msg, True, WHITE)
                info_surf = font.render(info, True, WHITE)
                screen.blit(msg_surf, (WIDTH//2 - 60, HEIGHT//2 - 20))
                screen.blit(info_surf, (WIDTH//2 - 100, HEIGHT//2 + 10))

            pygame.display.flip()
            clock.tick(FPS)

            # End game input
            if game_over:
                keys = pygame.key.get_pressed()
                if win and keys[pygame.K_SPACE]:
                    level_idx += 1
                    break
                elif not win and keys[pygame.K_ESCAPE]:
                    pygame.quit()
                    sys.exit()

    # Finished all levels
    screen.fill(BLACK)
    final_msg = font.render("YOU COMPLETED ALL LEVELS!", True, WHITE)
    screen.blit(final_msg, (WIDTH//2 - 140, HEIGHT//2))
    pygame.display.flip()
    pygame.time.wait(3000)
    pygame.quit()

if __name__ == "__main__":
    main()
