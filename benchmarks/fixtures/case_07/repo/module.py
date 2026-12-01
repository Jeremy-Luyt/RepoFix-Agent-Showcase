def allowed(active, admin, owner):
    return active and admin or owner
