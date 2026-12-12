import pygame

pygame.init()

# Полноэкранный чёрный режим без V-Sync
screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN, vsync=0)
pygame.display.set_caption("FPS Benchmark")
clock = pygame.time.Clock()
font = pygame.font.SysFont("Consolas", 36, bold=True)

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT or (
            event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
        ):
            running = False

    screen.fill((0, 0, 0))

    fps = int(clock.get_fps())
    fps_text = font.render(f"FPS: {fps}", True, (0, 255, 0))
    screen.blit(fps_text, (20, 20))

    pygame.display.flip()
    clock.tick(0)  # Без ограничения кадров

pygame.quit()
