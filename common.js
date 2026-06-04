/**
 * ShrinkFlow - Common Global Scripts
 * Manages global configurations (Logout handlers).
 */

document.addEventListener('DOMContentLoaded', () => {
    // ------------------------------------------
    // GLOBAL LOGOUT PIPELINE
    // ------------------------------------------
    const logoutBtn = document.getElementById('nav-logout-btn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', (e) => {
            e.preventDefault();
            // Reset session authentication key
            localStorage.removeItem('isLoggedIn');
            // Redirect to login page
            window.location.href = 'login.html';
        });
    }
});
