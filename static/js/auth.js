document.addEventListener("DOMContentLoaded", function () {
    const container = document.getElementById("container");
    if (!container) return;

    const loginFailed = container.dataset.loginFailed;

    // ✅ Always start on LOGIN
    container.classList.remove("right-panel-active");

    // ✅ Slide ONLY if backend explicitly says "true"
    if (loginFailed === "true") {
        setTimeout(() => {
            container.classList.add("right-panel-active");
        }, 700); // Pinterest-style delay
    }
});

// Manual switches
function switchToRegister() {
    document.getElementById("container")
        .classList.add("right-panel-active");
}

function switchToLogin() {
    document.getElementById("container")
        .classList.remove("right-panel-active");
}
