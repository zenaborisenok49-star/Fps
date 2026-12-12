import pygame

pygame.init()

screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN, vsync=0)
pygame.display.set_caption("FPS Benchmark MAX")
pygame.mouse.set_visible(False)

clock = pygame.time.Clock()
font = pygame.font.SysFont("Consolas", 36, bold=True)

screen.fill((0, 0, 0))
pygame.display.flip()

dirty_rect = pygame.Rect(20, 20, 320, 45)
fps_surface = font.render("FPS: 0", True, (0, 255, 0))
last_text_update = 0

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT or (
            event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
        ):
            running = False

    now = pygame.time.get_ticks()
    if now - last_text_update >= 100:
        fps = int(clock.get_fps())
        fps_surface = font.render(f"FPS: {fps}", True, (0, 255, 0))
        last_text_update = now

    screen.fill((0, 0, 0), dirty_rect)
    screen.blit(fps_surface, (20, 20))
    pygame.display.update(dirty_rect)
    clock.tick()

pygame.quit()
