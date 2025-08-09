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