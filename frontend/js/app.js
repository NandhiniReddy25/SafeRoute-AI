// ============================================================
// SafeRoute AI
// frontend/js/app.js
// ============================================================

import { initializeApp } from
    "https://www.gstatic.com/firebasejs/12.19.0/firebase-app.js";

import {
    getAuth,
    GoogleAuthProvider,
    signInWithPopup,
    signInWithRedirect,
    onAuthStateChanged,
    signOut,
    updateProfile
} from "https://www.gstatic.com/firebasejs/12.19.0/firebase-auth.js";

import { firebaseConfig } from "./firebase-config.js";


// ============================================================
// CONFIG
// ============================================================

const BACKEND_URL = "http://127.0.0.1:8000";

const NOMINATIM_URL =
    "https://nominatim.openstreetmap.org/search";


// ============================================================
// FIREBASE
// ============================================================

let firebaseApp = null;
let auth = null;
let googleProvider = null;

try {

    firebaseApp = initializeApp(firebaseConfig);

    auth = getAuth(firebaseApp);

    googleProvider = new GoogleAuthProvider();

    googleProvider.setCustomParameters({
        prompt: "select_account"
    });

    console.log("Firebase initialized successfully");

} catch (error) {

    console.error(
        "Firebase initialization failed:",
        error
    );
}


// ============================================================
// GLOBAL STATE
// ============================================================

let map = null;

let userMarker = null;
let destinationMarker = null;
let startMarker = null;

let liveRiskMarker = null;
let liveRiskCircle = null;

let shortestRouteLayer = null;
let fastestRouteLayer = null;
let safestRouteLayer = null;

let selectedDestination = null;
let selectedStart = null;
let currentLocation = null;

let currentRoutes = null;
let selectedRoute = null;
let selectedRouteType = null;

let drivingMode = false;
let watchId = null;
// =========================================================
// POST-TRIP SAFETY REPORT DATA
// =========================================================

let tripStartTime = null;
let tripEndTime = null;

let tripRiskSamples = [];

let tripHighRiskCount = 0;

let tripHighestRisk = 0;

let tripRiskLocations = new Set();
// ============================================================
// TRANSPORT MODE
// ============================================================

const TRANSPORT_MODES = {
    car: {
        name: "Car",
        icon: "🚗",
        speedKmh: 35
    },

    bus: {
        name: "Bus",
        icon: "🚌",
        speedKmh: 20
    },

    walk: {
        name: "Walk",
        icon: "🚶",
        speedKmh: 5
    }
};

let selectedTransportMode = "car";

let destinationSearchTimer = null;
let startSearchTimer = null;

let riskHotspotMarkers = [];

let userArrowIcon = null;
let riskWarningActive = false;
let lastRiskWarningId = null;
let lastAheadWarningId = null;
let aheadWarningActive = false;
// ============================================================
// DOM HELPERS
// ============================================================

function getElement(id) {
    return document.getElementById(id);
}


function cacheDOM() {

    window.dom = {

        splashScreen: getElement("splashScreen"),

        loginScreen: getElement("loginScreen"),

        appScreen: getElement("appScreen"),

        googleLoginBtn:
            getElement("googleLoginBtn"),

        googleLoginButton:
            getElement("googleLoginButton"),

        destinationInput:
            getElement("destinationInput"),

        destinationSearch:
            getElement("destinationSearch"),

        destinationSearchBtn:
            getElement("destinationSearchBtn"),

        startInput:
            getElement("startInput"),

        startSearch:
            getElement("startSearch"),

        startSearchBtn:
            getElement("startSearchBtn"),

        locationBtn:
            getElement("locationBtn"),

        currentLocationButton:
            getElement("currentLocationButton"),

        
        findRoutesBtn:
            getElement("findRoutesBtn"),

        searchRouteBtn:
            getElement("searchRouteBtn"),

        searchBtn:
            getElement("searchBtn"),


        clearBtn:
            getElement("clearBtn"),

        menuBtn:
    getElement("menuButton"),

menu:
    getElement("userMenu"),

userMenuBtn:
    getElement("menuButton"),

logoutBtn:
    getElement("logoutButton"),

clearRouteMenuBtn:
    getElement("clearRouteButton"),

profileBtn:
    getElement("editProfileButton"),

profileAvatarText:
    getElement("profileAvatar"),

profileNameInput:
    getElement("profileNameInput"),

profileEmailInput:
    getElement("profileEmailInput"),

profileSaveStatus:
    getElement("profileSaveStatus"),

saveProfileBtn:
    getElement("saveProfileBtn"),

cancelProfileBtn:
    getElement("cancelProfileEdit"),

closeProfileModalBtn:
    getElement("closeProfileModal"),

editProfileBtn:
    getElement("editProfileBtn"),

settingsBtn:
    getElement("settingsBtn"),

profileModal:
    getElement("profileModal"),

// ========================================================
// PROFILE
// ========================================================

profileBtn:
    getElement("profileButton"),

profileModal:
    getElement("profileModal"),

profileAvatarText:
    getElement("profileAvatar"),

profileNameInput:
    getElement("profileNameInput"),

profileEmailInput:
    getElement("profileEmailInput"),

profileSaveStatus:
    getElement("profileSaveStatus"),

saveProfileBtn:
    getElement("saveProfileButton"),

cancelProfileBtn:
    getElement("cancelProfileButton"),

closeProfileModalBtn:
    getElement("closeProfileModal"),

        distance:
            getElement("distance"),

        duration:
            getElement("duration"),

        startJourneyBtn:
    getElement("startJourneyBtn"),

stopJourneyBtn:
    getElement("stopJourneyBtn"),

routesContainer:
    getElement("routesContainer"),
        routeRecommendation:
            getElement("routeRecommendation"),

        travelModeButtons: document.querySelectorAll(".travelMode"),
        riskCard:
            getElement("riskCard"),

        riskScore:
            getElement("riskScore"),

        riskLevel:
            getElement("riskLevel"),

        roadName:
            getElement("roadName"),

        map:
            getElement("map")
    };

}


// ============================================================
// APPLICATION START
// ============================================================

document.addEventListener(
    "DOMContentLoaded",
    initializeApplication
);


function initializeApplication() {

    cacheDOM();

    initializeSplashScreen();

    initializeMap();

    createSearchContainers();

    initializeJourneyButtons();

    attachEventListeners();

    initializeFirebaseAuth();

    loadRiskHotspots();

    checkBackend();

}


// ============================================================
// SPLASH SCREEN
// ============================================================

function initializeSplashScreen() {

    const splash =
        window.dom.splashScreen;

    if (!splash) {
        return;
    }

    setTimeout(() => {

        splash.style.opacity = "0";

        setTimeout(() => {

            splash.style.display = "none";

        }, 500);

    }, 3000);

}


// ============================================================
// FIREBASE AUTH
// ============================================================

function initializeFirebaseAuth() {

    const loginButtons = [
    window.dom.googleLoginBtn,
    window.dom.googleLoginButton
].filter(Boolean);


console.log(
    "Google login buttons found:",
    loginButtons.length
);


loginButtons.forEach(
    button => {

        button.addEventListener(
            "click",
            loginWithGoogle
        );

        console.log(
            "Google login listener attached:",
            button.id
        );

    }
);

    if (!auth) {

        console.error(
            "Firebase Auth is not initialized."
        );

        return;
    }

    onAuthStateChanged(
        auth,
        (user) => {

            if (user) {

                console.log(
                    "Authenticated user:",
                    user.email
                );
                window.safeRouteFirebaseUser = user;
                updateUserProfileUI(user);

                showLoggedInUser(user);

            } else {

                console.log(
                    "No authenticated user"
                );

                showLoggedOutUser();

            }

        }
    );

}

function updateUserProfileUI(user) {

    if (!user) {
        return;
    }

    const name =
        user.displayName ||
        "SafeRoute User";

    const email =
        user.email ||
        "-";

    const photo =
        user.photoURL ||
        "";

    const avatarLetter =
        name
            .trim()
            .charAt(0)
            .toUpperCase() ||
        "U";


    /* =========================
       MENU
    ========================= */

    const userName =
        document.getElementById(
            "userName"
        );

    const userEmail =
        document.getElementById(
            "userEmail"
        );

    const menuAvatar =
        document.getElementById(
            "menuUserAvatar"
        );


    if (userName) {
        userName.textContent =
            name;
    }

    if (userEmail) {
        userEmail.textContent =
            email;
    }


    if (menuAvatar) {

        if (photo) {

            menuAvatar.innerHTML =
                `<img
                    src="${photo}"
                    alt="Profile"
                >`;

        } else {

            menuAvatar.textContent =
                avatarLetter;
        }
    }


    /* =========================
       PROFILE MODAL
    ========================= */

    const profileAvatarText =
    document.getElementById("profileAvatar");

    const profileEmail =
        document.getElementById(
            "profileAccountEmail"
        );

    const profileNameInput =
        document.getElementById(
            "profileNameInput"
        );

    const profileEmailInput =
        document.getElementById(
            "profileEmailInput"
        );


    if (profileEmail) {
        profileEmail.textContent =
            email;
    }

    if (profileEmailInput) {
        profileEmailInput.value =
            email;
    }
    const profileAccountEmail =
    document.getElementById(
        "profileAccountEmail"
    );

if (profileAccountEmail) {
    profileAccountEmail.textContent = email;
}

    if (profileNameInput) {
        profileNameInput.value =
            name;
    }


    if (profileAvatar) {

        if (photo) {

            profileAvatar.innerHTML =
                `<img
                    src="${photo}"
                    alt="Profile"
                >`;

        } else {

            profileAvatar.textContent =
                avatarLetter;
        }
    }
}


async function loginWithGoogle() {

    console.log("=================================");
    console.log("GOOGLE LOGIN BUTTON CLICKED");
    console.log("=================================");


    if (!auth) {

        console.error(
            "Firebase Auth object is not available."
        );

        alert(
            "Firebase authentication is not initialized."
        );

        return;

    }


    if (!googleProvider) {

        console.error(
            "Google provider is not available."
        );

        alert(
            "Google authentication provider is not initialized."
        );

        return;

    }


    try {

        console.log(
            "Opening Google sign-in popup..."
        );


        const result =
            await signInWithPopup(
                auth,
                googleProvider
            );


        console.log(
            "Google login successful!"
        );

        console.log(
            "User:",
            result.user
        );

        console.log(
            "Email:",
            result.user.email
        );


        // Firebase auth state listener will also
        // call showLoggedInUser(), but we call it
        // here immediately for a faster UI response.

        showLoggedInUser(
            result.user
        );


    } catch (error) {

        console.error(
            "================================="
        );

        console.error(
            "GOOGLE LOGIN FAILED"
        );

        console.error(
            "Error code:",
            error.code
        );

        console.error(
            "Error message:",
            error.message
        );

        console.error(
            "Full error:",
            error
        );

        console.error(
            "================================="
        );


        let message =
            "Google sign-in failed.";


        switch (error.code) {

            case "auth/popup-blocked":

                message =
                    "The Google login popup was blocked by your browser. Please allow popups for this site and try again.";

                break;


            case "auth/popup-closed-by-user":

                message =
                    "The Google login window was closed before signing in.";

                break;


            case "auth/cancelled-popup-request":

                message =
                    "Another Google login request is already running.";

                break;


            case "auth/unauthorized-domain":

                message =
                    "This website domain is not authorized in Firebase Authentication.";

                break;


            case "auth/operation-not-allowed":

                message =
                    "Google Sign-In is not enabled in Firebase Authentication.";

                break;


            case "auth/invalid-api-key":

                message =
                    "The Firebase API key is invalid. Please check firebase-config.js.";

                break;


            case "auth/network-request-failed":

                message =
                    "Network error while connecting to Firebase. Check your internet connection.";

                break;


            default:

                message =
                    "Google sign-in failed: " +
                    (
                        error.message ||
                        error.code ||
                        "Unknown error"
                    );

                break;

        }


        alert(message);

    }

}
function showLoggedInUser(user) {

    const loginScreen =
        window.dom.loginScreen;

    const appScreen =
        window.dom.appScreen;

    if (loginScreen) {

        loginScreen.style.display = "none";
        loginScreen.style.visibility = "hidden";

    }

    if (appScreen) {

        appScreen.style.display = "block";
        appScreen.style.visibility = "visible";

    }

    if (window.dom.userName) {

        window.dom.userName.textContent =
            user.displayName ||
            "SafeRoute User";

    }

    if (window.dom.userEmail) {

        window.dom.userEmail.textContent =
            user.email || "";

    }

    if (
        window.dom.userPhoto &&
        user.photoURL
    ) {

        window.dom.userPhoto.src =
            user.photoURL;

    }

    setTimeout(() => {

        if (map) {

            map.invalidateSize();

        }

    }, 300);

}


function showLoggedOutUser() {

    const loginScreen =
        window.dom.loginScreen;

    const appScreen =
        window.dom.appScreen;

    if (loginScreen) {

        loginScreen.style.display = "flex";
        loginScreen.style.visibility = "visible";

    }

    // IMPORTANT:
    // Previous code incorrectly used app.style.
    // It must be appScreen.

    if (appScreen) {

        appScreen.style.display = "none";
        appScreen.style.visibility = "hidden";

    }

}


async function logoutUser() {

    if (!auth) {
        return;
    }

    try {

        stopLiveLocationTracking();

        drivingMode = false;

        await signOut(auth);

        console.log(
            "User signed out"
        );

    } catch (error) {

        console.error(
            "Logout failed:",
            error
        );

    }

}


// ============================================================
// MAP
// ============================================================

function initializeMap() {

    if (!window.dom.map) {

        console.error(
            "Map container not found."
        );

        return;
    }

    if (
        typeof L === "undefined"
    ) {

        console.error(
            "Leaflet is not loaded."
        );

        return;
    }

    map = L.map(
        window.dom.map,
        {
            zoomControl: false
        }
    ).setView(
        [17.3850, 78.4867],
        12
    );

    L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            maxZoom: 19,

            attribution:
                "&copy; OpenStreetMap contributors"
        }
    ).addTo(map);

    L.control.zoom({
        position: "bottomright"
    }).addTo(map);

    userArrowIcon = L.divIcon({

        className:
            "user-location-arrow",

        html: `
            <div style="
                width: 22px;
                height: 22px;
                background: #2563eb;
                border: 3px solid white;
                border-radius: 50% 50% 50% 0;
                transform: rotate(-45deg);
                box-shadow: 0 2px 8px rgba(0,0,0,0.35);
            "></div>
        `,

        iconSize: [28, 28],

        iconAnchor: [14, 14]

    });

    window.safeRouteMap = map;

    console.log(
        "Map initialized"
    );

}


// ============================================================
// EVENT LISTENERS
// ============================================================

function attachEventListeners() {

    const dom = window.dom;

    // ========================================================
    // GOOGLE LOGIN
    // ========================================================
    // Firebase login listener is attached in initializeFirebaseAuth().
    // Do not attach it here.


    // ========================================================
    // DESTINATION SEARCH
    // ========================================================

    if (dom.destinationSearchBtn) {

        dom.destinationSearchBtn.addEventListener(
            "click",
            () => {

                searchDestination(
                    dom.destinationInput?.value || ""
                );

            }
        );

    }


    if (dom.destinationInput) {

        dom.destinationInput.addEventListener(
            "input",
            handleDestinationTyping
        );

        dom.destinationInput.addEventListener(
            "keydown",
            (event) => {

                if (event.key === "Enter") {

                    event.preventDefault();

                    searchDestination(
                        dom.destinationInput.value
                    );

                }

            }
        );

    }


    // ========================================================
    // START LOCATION SEARCH
    // ========================================================

    if (dom.startSearchBtn) {

        dom.startSearchBtn.addEventListener(
            "click",
            () => {

                searchStart(
                    dom.startInput?.value || ""
                );

            }
        );

    }


    if (dom.startInput) {

        dom.startInput.addEventListener(
            "input",
            handleStartTyping
        );

        dom.startInput.addEventListener(
            "keydown",
            (event) => {

                if (event.key === "Enter") {

                    event.preventDefault();

                    searchStart(
                        dom.startInput.value
                    );

                }

            }
        );

    }


    // ========================================================
    // CURRENT LOCATION
    // ========================================================

    if (dom.locationBtn) {

        dom.locationBtn.addEventListener(
            "click",
            useCurrentLocationAsStart
        );

    }


    if (
        dom.currentLocationButton &&
        dom.currentLocationButton !== dom.locationBtn
    ) {

        dom.currentLocationButton.addEventListener(
            "click",
            useCurrentLocationAsStart
        );

    }


    // ========================================================
    // FIND ROUTES
    // ========================================================

    if (dom.findRoutesBtn) {

        dom.findRoutesBtn.addEventListener(
            "click",
            getRoutes
        );

    }


    // ========================================================
    // SEARCH ROUTE
    // ========================================================

    if (
        dom.searchRouteBtn &&
        dom.searchRouteBtn !== dom.findRoutesBtn
    ) {

        dom.searchRouteBtn.addEventListener(
            "click",
            getRoutes
        );

    }


    // ========================================================
    // FIND SAFER ROUTES
    // ========================================================

    if (dom.searchBtn) {

        console.log(
            "Find Safer Routes button found"
        );

        dom.searchBtn.addEventListener(
            "click",
            findSaferRoute
        );

    }

        // ========================================================
    // TRANSPORT MODE
    // ========================================================

    if (dom.travelModeButtons) {
    dom.travelModeButtons.forEach(button => {
        button.addEventListener("click", () => {
            const mode = button.dataset.mode;

            selectTransportMode(mode);
        });
    });
}
    // ========================================================
    // START JOURNEY
    // ========================================================

    if (dom.startJourneyBtn) {

        dom.startJourneyBtn.addEventListener(
            "click",
            startDriving
        );

    }


    // ========================================================
    // STOP JOURNEY
    // ========================================================

    if (dom.stopJourneyBtn) {

        dom.stopJourneyBtn.addEventListener(
            "click",
            stopJourney
        );

    }
// ========================================================
// POST-TRIP REPORT CLOSE
// ========================================================

const closeTripReportBtn =
    document.getElementById(
        "closeTripReportBtn"
    );

if (closeTripReportBtn) {

    closeTripReportBtn.addEventListener(
        "click",
        closePostTripSafetyReport
    );

}

    // ========================================================
    // CLEAR ROUTES
    // ========================================================

    if (dom.clearBtn) {

        dom.clearBtn.addEventListener(
            "click",
            clearRoutes
        );

    }

// ========================================================
// USER MENU
// ========================================================

if (dom.menuBtn) {

    dom.menuBtn.addEventListener(
        "click",
        (event) => {

            event.stopPropagation();

            if (!dom.menu) {
                return;
            }

            dom.menu.classList.toggle("open");

        }
    );

}
    // ========================================================
    // LOGOUT
    // ========================================================

    if (dom.logoutBtn) {

        dom.logoutBtn.addEventListener(
            "click",
            logoutUser
        );

    }

}
// ========================================================
// PROFILE
// ========================================================

if (dom.profileBtn) {

    dom.profileBtn.addEventListener(
        "click",
        openProfileModal
    );

}


if (dom.saveProfileBtn) {

    dom.saveProfileBtn.addEventListener(
        "click",
        saveProfileChanges
    );

}


if (dom.cancelProfileBtn) {

    dom.cancelProfileBtn.addEventListener(
        "click",
        closeProfileModal
    );

}


if (dom.closeProfileModalBtn) {

    dom.closeProfileModalBtn.addEventListener(
        "click",
        closeProfileModal
    );

}


if (dom.profileModal) {

    dom.profileModal.addEventListener(
        "click",
        (event) => {

            if (
                event.target ===
                dom.profileModal
            ) {

                closeProfileModal();

            }

        }
    );

}

// ========================================================
// PROFILE FUNCTIONS
// ========================================================

function getUserInitial(user) {

    const source =
        user?.displayName ||
        user?.email ||
        "U";

    return source
        .trim()
        .charAt(0)
        .toUpperCase();

}


function openProfileModal() {

    const user =
        auth.currentUser;

    if (!user) {

        console.warn(
            "No authenticated user."
        );

        return;

    }

    const dom = window.dom;

    if (dom.profileNameInput) {

        dom.profileNameInput.value =
            user.displayName || "";

    }

    if (dom.profileEmailInput) {

        dom.profileEmailInput.value =
            user.email || "";

    }

    if (dom.profileAvatarText) {

        dom.profileAvatarText.textContent =
            getUserInitial(user);

    }

    if (dom.profileSaveStatus) {

        dom.profileSaveStatus.textContent =
            "";

    }

    if (dom.menu) {

        dom.menu.classList.remove(
            "open"
        );

    }

    if (dom.profileModal) {

        dom.profileModal.classList.add(
            "show"
        );

    }

}


function closeProfileModal() {

    const dom = window.dom;

    if (dom.profileModal) {

        dom.profileModal.classList.remove(
            "show"
        );

    }

}


async function saveProfileChanges() {

    const user = auth.currentUser;
    const dom = window.dom;

    if (!user) {

        console.warn(
            "No authenticated user."
        );

        return;
    }

    if (!dom.profileNameInput) {

        console.error(
            "Profile name input not found."
        );

        return;
    }

    const newName =
        dom.profileNameInput.value.trim();

    if (!newName) {

        if (dom.profileSaveStatus) {
            dom.profileSaveStatus.textContent =
                "Please enter your name.";
        }

        return;
    }

    if (dom.saveProfileBtn) {

        dom.saveProfileBtn.disabled = true;

        dom.saveProfileBtn.textContent =
            "Saving...";
    }

    if (dom.profileSaveStatus) {
        dom.profileSaveStatus.textContent =
            "";
    }

    try {

        await updateProfile(
            user,
            {
                displayName: newName
            }
        );

        /*
         * Update Firebase user object locally.
         */
        await user.reload();

        const updatedUser =
            auth.currentUser;

        /*
         * Update menu name.
         */
        if (dom.userName) {

            dom.userName.textContent =
                updatedUser.displayName ||
                newName;
        }

        /*
         * Update profile avatar.
         */
        const initial =
            (
                updatedUser.displayName ||
                updatedUser.email ||
                "U"
            )
            .trim()
            .charAt(0)
            .toUpperCase();

        if (dom.profileAvatarText) {

            dom.profileAvatarText.textContent =
                initial;
        }

        /*
         * Update menu avatar.
         */
        const menuAvatar =
            document.getElementById(
                "menuUserAvatar"
            );

        if (menuAvatar) {

            menuAvatar.textContent =
                initial;
        }

        /*
         * Success message.
         */
        if (dom.profileSaveStatus) {

            dom.profileSaveStatus.textContent =
                "Profile updated successfully.";

            dom.profileSaveStatus.style.color =
                "#16a34a";
        }

        /*
         * Restore button text.
         */
        if (dom.saveProfileBtn) {

            dom.saveProfileBtn.textContent =
                "Save Changes";
        }

        /*
         * Close after a short delay.
         */
        setTimeout(
            function () {

                closeProfileModal();

            },
            800
        );

    } catch (error) {

        console.error(
            "Profile update failed:",
            error
        );

        if (dom.profileSaveStatus) {

            dom.profileSaveStatus.textContent =
                error.message ||
                "Unable to update profile.";

            dom.profileSaveStatus.style.color =
                "#dc2626";
        }

        if (dom.saveProfileBtn) {

            dom.saveProfileBtn.textContent =
                "Save Changes";
        }

    } finally {

        if (dom.saveProfileBtn) {

            dom.saveProfileBtn.disabled =
                false;
        }
    }
}
// ============================================================
// TRANSPORT MODE
// ============================================================

function selectTransportMode(mode) {
    if (!TRANSPORT_MODES[mode]) {
        console.warn("Invalid transport mode:", mode);
        return;
    }

    selectedTransportMode = mode;

    console.log("Transport mode selected:", mode);

    // Update active button
    document.querySelectorAll(".travelMode").forEach(button => {
        button.classList.remove("active");
    });

    const selectedButton = document.querySelector(
        `.travelMode[data-mode="${mode}"]`
    );

    if (selectedButton) {
        selectedButton.classList.add("active");
    }

    // Update main route ETA
    if (selectedRoute) {
        updateRouteSummary(selectedRoute);
    }

    // Update all route cards
    if (currentRoutes) {
        updateRouteCards(currentRoutes);
    }

    // Update live journey ETA
    if (drivingMode && currentLocation) {
        updateDrivingPosition(
            currentLocation.lat,
            currentLocation.lon
        );
    }
}

function calculateTransportETA(distanceKm, mode = selectedTransportMode) {
    const distance = Number(distanceKm);

    if (!Number.isFinite(distance) || distance <= 0) {
        return 0;
    }

    const transport = TRANSPORT_MODES[mode] || TRANSPORT_MODES.car;

    const speed = Number(transport.speedKmh);

    if (!Number.isFinite(speed) || speed <= 0) {
        return 0;
    }

    return (distance / speed) * 60;
}
function formatTransportETA(minutes) {
    const mins = Math.max(0, Math.round(Number(minutes) || 0));

    if (mins < 1) {
        return "< 1 min";
    }

    if (mins < 60) {
        return `${mins} min`;
    }

    const hours = Math.floor(mins / 60);
    const remainingMinutes = mins % 60;

    if (remainingMinutes === 0) {
        return `${hours} hr`;
    }

    return `${hours} hr ${remainingMinutes} min`;
}
// ============================================================
// SEARCH CONTAINERS
// ============================================================

function createSearchContainers() {

    createSuggestionContainer(
        window.dom.destinationInput,
        "destinationSuggestions"
    );

    createSuggestionContainer(
        window.dom.startInput,
        "startSuggestions"
    );

}


function createSuggestionContainer(
    input,
    id
) {

    if (!input) {
        return;
    }

    if (document.getElementById(id)) {
        return;
    }

    const container =
        document.createElement("div");

    container.id = id;

    container.className =
        "search-suggestions";

    container.style.position =
        "absolute";

    container.style.left = "0";

    container.style.right = "0";

    container.style.top = "100%";

    container.style.zIndex = "9999";

    container.style.background =
        "white";

    container.style.borderRadius =
        "0 0 10px 10px";

    container.style.boxShadow =
        "0 4px 14px rgba(0,0,0,0.15)";

    const parent =
        input.parentElement;

    if (
        parent &&
        getComputedStyle(parent).position ===
            "static"
    ) {

        parent.style.position =
            "relative";

    }

    if (parent) {

        parent.appendChild(
            container
        );

    }

}


// ============================================================
// DESTINATION TYPING
// ============================================================

function handleDestinationTyping(event) {

    const query =
        event.target.value.trim();

    clearTimeout(
        destinationSearchTimer
    );

    if (query.length < 3) {

        hideSuggestions(
            "destinationSuggestions"
        );

        return;
    }

    destinationSearchTimer =
        setTimeout(
            () => {

                searchNominatim(
                    query,
                    "destination"
                );

            },
            450
        );

}


// ============================================================
// START TYPING
// ============================================================

function handleStartTyping(event) {

    const query =
        event.target.value.trim();

    clearTimeout(
        startSearchTimer
    );

    if (query.length < 3) {

        hideSuggestions(
            "startSuggestions"
        );

        return;
    }

    startSearchTimer =
        setTimeout(
            () => {

                searchNominatim(
                    query,
                    "start"
                );

            },
            450
        );

}


// ============================================================
// NOMINATIM SEARCH
// ============================================================

async function searchNominatim(
    query,
    type
) {

    try {

        const url =
            new URL(
                NOMINATIM_URL
            );

        url.searchParams.set(
            "q",
            query + ", Hyderabad, India"
        );

        url.searchParams.set(
            "format",
            "json"
        );

        url.searchParams.set(
            "limit",
            "6"
        );

        url.searchParams.set(
            "countrycodes",
            "in"
        );

        const response =
            await fetch(
                url.toString(),
                {
                    headers: {
                        "Accept":
                            "application/json"
                    }
                }
            );

        if (!response.ok) {

            throw new Error(
                "Geocoding failed: " +
                response.status
            );

        }

        const results =
            await response.json();

        showSearchSuggestions(
            results,
            type
        );

    } catch (error) {

        console.error(
            "Nominatim search failed:",
            error
        );

    }

}


// ============================================================
// SHOW SEARCH SUGGESTIONS
// ============================================================

function showSearchSuggestions(
    results,
    type
) {

    const containerId =
        type === "destination"
            ? "destinationSuggestions"
            : "startSuggestions";

    const container =
        document.getElementById(
            containerId
        );

    if (!container) {
        return;
    }

    container.innerHTML = "";

    if (
        !Array.isArray(results) ||
        results.length === 0
    ) {

        container.style.display =
            "none";

        return;
    }

    results.forEach(
        (result) => {

            const item =
                document.createElement(
                    "div"
                );

            item.style.padding =
                "10px 12px";

            item.style.cursor =
                "pointer";

            item.style.borderBottom =
                "1px solid #eee";

            item.textContent =
                result.display_name;

            item.addEventListener(
                "click",
                () => {

                    selectSearchResult(
                        result,
                        type
                    );

                }
            );

            item.addEventListener(
                "mouseenter",
                () => {

                    item.style.background =
                        "#f3f4f6";

                }
            );

            item.addEventListener(
                "mouseleave",
                () => {

                    item.style.background =
                        "white";

                }
            );

            container.appendChild(
                item
            );

        }
    );

    container.style.display =
        "block";

}


// ============================================================
// SELECT SEARCH RESULT
// ============================================================

function selectSearchResult(
    result,
    type
) {

    const lat =
        Number(result.lat);

    const lon =
        Number(result.lon);

    if (
        !Number.isFinite(lat) ||
        !Number.isFinite(lon)
    ) {

        return;

    }

    const location = {

        lat,

        lon,

        displayName:
            result.display_name

    };


    if (type === "destination") {

        selectedDestination =
            location;

        if (window.dom.destinationInput) {

            window.dom.destinationInput.value =
                result.display_name;

        }

        hideSuggestions(
            "destinationSuggestions"
        );

        updateDestinationMarker(
            lat,
            lon
        );

    } else {

        selectedStart =
            location;

        if (window.dom.startInput) {

            window.dom.startInput.value =
                result.display_name;

        }

        hideSuggestions(
            "startSuggestions"
        );

        updateStartMarker(
            lat,
            lon
        );

    }


    if (map) {

        map.setView(
            [lat, lon],
            Math.max(
                map.getZoom(),
                14
            )
        );

    }

}


function hideSuggestions(id) {

    const element =
        document.getElementById(id);

    if (element) {

        element.style.display =
            "none";

        element.innerHTML = "";

    }

}


// ============================================================
// DIRECT SEARCH
// ============================================================

async function searchDestination(query) {

    query = query.trim();

    if (query.length < 2) {

        return;

    }

    try {

        const url =
            new URL(
                NOMINATIM_URL
            );

        url.searchParams.set(
            "q",
            query + ", Hyderabad, India"
        );

        url.searchParams.set(
            "format",
            "json"
        );

        url.searchParams.set(
            "limit",
            "1"
        );

        const response =
            await fetch(
                url.toString()
            );

        const results =
            await response.json();

        if (
            !results ||
            results.length === 0
        ) {

            alert(
                "Destination could not be found."
            );

            return;

        }

        selectSearchResult(
            results[0],
            "destination"
        );

    } catch (error) {

        console.error(
            "Destination search error:",
            error
        );

    }

}


async function searchStart(query) {

    query = query.trim();

    if (query.length < 2) {

        return;

    }

    try {

        const url =
            new URL(
                NOMINATIM_URL
            );

        url.searchParams.set(
            "q",
            query + ", Hyderabad, India"
        );

        url.searchParams.set(
            "format",
            "json"
        );

        url.searchParams.set(
            "limit",
            "1"
        );

        const response =
            await fetch(
                url.toString()
            );

        const results =
            await response.json();

        if (
            !results ||
            results.length === 0
        ) {

            alert(
                "Starting location could not be found."
            );

            return;

        }

        selectSearchResult(
            results[0],
            "start"
        );

    } catch (error) {

        console.error(
            "Start search error:",
            error
        );

    }

}


// ============================================================
// MARKERS
// ============================================================

function updateDestinationMarker(
    lat,
    lon
) {

    if (!map) {
        return;
    }

    if (destinationMarker) {

        map.removeLayer(
            destinationMarker
        );

    }

    destinationMarker =
        L.marker(
            [lat, lon]
        )
        .addTo(map)
        .bindPopup(
            "<b>Destination</b>"
        );

}

function initializeJourneyButtons() {

    if (window.dom.startJourneyBtn) {

        window.dom.startJourneyBtn.disabled =
            false;

        window.dom.startJourneyBtn.textContent =
            "Start Journey";

    }


    if (window.dom.stopJourneyBtn) {

        window.dom.stopJourneyBtn.disabled =
            true;

    }

}
function updateStartMarker(
    lat,
    lon
) {

    if (!map) {
        return;
    }

    if (startMarker) {

        map.removeLayer(
            startMarker
        );

    }

    startMarker =
        L.circleMarker(
            [lat, lon],
            {
                radius: 8,

                color: "#2563eb",

                fillColor: "#2563eb",

                fillOpacity: 1,

                weight: 3
            }
        )
        .addTo(map)
        .bindPopup(
            "<b>Start</b>"
        );

}


// ============================================================
// CURRENT LOCATION
// ============================================================
async function useCurrentLocationAsStart() {

    console.log(
        "Current Location button clicked"
    );


    if (!navigator.geolocation) {

        alert(
            "Geolocation is not supported by this browser."
        );

        return;

    }


    // --------------------------------------------------------
    // Check browser location permission
    // --------------------------------------------------------

    try {

        if (navigator.permissions) {

            const permission =
                await navigator.permissions.query({
                    name: "geolocation"
                });


            console.log(
                "Location permission:",
                permission.state
            );


            if (
                permission.state ===
                "denied"
            ) {

                alert(
                    "Location permission is blocked. Please enable Location permission for this website in your browser settings and try again."
                );

                return;

            }

        }

    } catch (permissionError) {

        console.warn(
            "Could not check location permission:",
            permissionError
        );

    }


    // --------------------------------------------------------
    // Request current location
    // --------------------------------------------------------

    navigator.geolocation.getCurrentPosition(

        (position) => {

            const lat =
                position.coords.latitude;

            const lon =
                position.coords.longitude;

            const accuracy =
                position.coords.accuracy;


            currentLocation = {

                lat,

                lon,

                accuracy,

                heading:
                    position.coords.heading

            };


            selectedStart = {

                lat,

                lon,

                displayName:
                    "Current location"

            };


            if (window.dom.startInput) {

                window.dom.startInput.value =
                    "Current location";

            }


            updateUserMarker(
                lat,
                lon,
                position.coords.heading
            );


            if (map) {

                map.setView(
                    [lat, lon],
                    15
                );

            }


            console.log(
                "Current location:",
                lat,
                lon,
                "accuracy:",
                accuracy
            );


            // Start background GPS tracking
            startLiveLocationTracking();

        },


        (error) => {

            console.error(
                "Geolocation error:",
                error
            );


            if (
                error.code ===
                error.PERMISSION_DENIED
            ) {

                alert(
                    "Location permission was denied. Please allow location access for this website and click Current Location again."
                );

            } else if (
                error.code ===
                error.POSITION_UNAVAILABLE
            ) {

                alert(
                    "Your current location is unavailable. Please check your device GPS/location settings."
                );

            } else if (
                error.code ===
                error.TIMEOUT
            ) {

                alert(
                    "Location request timed out. Please try again."
                );

            } else {

                alert(
                    "Unable to get your current location."
                );

            }

        },


        {

            enableHighAccuracy: true,

            timeout: 15000,

            maximumAge: 0

        }

    );

}

// ============================================================
// USER MARKER
// ============================================================

function updateUserMarker(
    lat,
    lon,
    heading = null
) {

    if (!map) {
        return;
    }

    if (!userMarker) {

        userMarker =
            L.marker(
                [lat, lon],
                {
                    icon:
                        userArrowIcon
                }
            ).addTo(map);

    } else {

        userMarker.setLatLng(
            [lat, lon]
        );

    }

    if (
        Number.isFinite(
            Number(heading)
        )
    ) {

        const element =
            userMarker
                .getElement();

        if (element) {

            const arrow =
                element.querySelector(
                    "div"
                );

            if (arrow) {

                arrow.style.transform =
                    `rotate(${Number(heading) - 45}deg)`;

            }

        }

    }

}


// ============================================================
// RISK HOTSPOTS
// ============================================================

async function loadRiskHotspots() {

    try {

        const response =
            await fetch(
                `${BACKEND_URL}/risk-hotspots`
            );

        if (!response.ok) {

            throw new Error(
                `Hotspot request failed: ${response.status}`
            );

        }

        const data =
            await response.json();

        console.log(
            "Risk hotspots loaded:",
            data.count
        );

        displayRiskHotspots(
            data.hotspots || []
        );

    } catch (error) {

        console.error(
            "Risk hotspot loading failed:",
            error
        );

    }

}


function displayRiskHotspots(
    hotspots
) {

    if (!map) {
        return;
    }

    // Remove previous hotspot markers
    riskHotspotMarkers.forEach(
        marker => {

            try {
                map.removeLayer(marker);
            } catch (_) {}

        }
    );

    riskHotspotMarkers = [];


    hotspots.forEach(
        hotspot => {

            const lat =
                Number(
                    hotspot.latitude
                );

            const lon =
                Number(
                    hotspot.longitude
                );

            const risk =
                Number(
                    hotspot.risk
                );

            if (
                !Number.isFinite(lat) ||
                !Number.isFinite(lon) ||
                !Number.isFinite(risk)
            ) {
                return;
            }


            // ------------------------------------------------
            // RISK COLOR
            // ------------------------------------------------

            let color =
                "#22c55e";

            let level =
                "LOW";

            if (risk >= 60) {

                color =
                    "#ef4444";

                level =
                    "HIGH";

            } else if (risk >= 30) {

                color =
                    "#f59e0b";

                level =
                    "MEDIUM";

            }


            // ------------------------------------------------
            // OUTER RISK ZONE
            // ------------------------------------------------

            const riskRadius =
                risk >= 60
                    ? 180
                    : risk >= 30
                        ? 140
                        : 100;


            const riskCircle =
                L.circle(
                    [lat, lon],
                    {

                        radius:
                            riskRadius,

                        color,

                        fillColor:
                            color,

                        fillOpacity:
                            0.12,

                        weight:
                            1,

                        opacity:
                            0.35

                    }
                ).addTo(map);


            // ------------------------------------------------
            // CENTER MARKER
            // ------------------------------------------------

            const marker =
                L.circleMarker(
                    [lat, lon],
                    {

                        radius:
                            risk >= 60
                                ? 9
                                : 7,

                        color,

                        fillColor:
                            color,

                        fillOpacity:
                            0.85,

                        weight:
                            2

                    }
                ).addTo(map);


            // ------------------------------------------------
            // POPUP
            // ------------------------------------------------

            marker.bindPopup(`
    <div class="risk-hotspot-popup">

        <strong>
            🚨 Accident Risk Hotspot
        </strong>

        <hr>

        <div>
            <strong>📍 Location:</strong><br>
            ${escapeHtml(
                hotspot.location_name || "Unknown location"
            )}
        </div>

        <div style="margin-top:8px;">
            <strong>Risk Score:</strong>
            <span style="
                font-weight:700;
                color:${color};
            ">
                ${risk.toFixed(0)}/100
            </span>
        </div>

        <div style="margin-top:4px;">
            <strong>Risk Level:</strong>
            <span style="
                font-weight:700;
                color:${color};
            ">
                ${escapeHtml(
                    hotspot.risk_level || level
                )}
            </span>
        </div>

        <div style="margin-top:4px;">
            <strong>🛣️ Road:</strong>
            ${escapeHtml(
                hotspot.road_name || "Unknown"
            )}
        </div>

        <hr style="margin:10px 0;">

        <div>
            <strong>📊 Historical Accidents</strong>
        </div>

        <div style="
            margin-top:5px;
            line-height:1.6;
        ">
            <div>
                2023:
                <strong>
                    ${hotspot.accidents_2023 != null
                        ? Number(
                            hotspot.accidents_2023
                        ).toFixed(0)
                        : "N/A"
                    }
                </strong>
            </div>

            <div>
                2024:
                <strong>
                    ${hotspot.accidents_2024 != null
                        ? Number(
                            hotspot.accidents_2024
                        ).toFixed(0)
                        : "N/A"
                    }
                </strong>
            </div>

            <div>
                2025:
                <strong>
                    ${hotspot.accidents_2025 != null
                        ? Number(
                            hotspot.accidents_2025
                        ).toFixed(0)
                        : "N/A"
                    }
                </strong>
            </div>
        </div>

        <hr style="margin:10px 0;">

        <div>
            <strong>🔮 AI Risk Prediction</strong>
        </div>

        ${
            hotspot.predicted_accidents_2025 != null
            ? `
                <div style="
                    margin-top:6px;
                    padding:8px;
                    border-radius:8px;
                    background:rgba(59,130,246,0.08);
                ">
                    <div>
                        <strong>
                            Predicted Accidents:
                        </strong>
                        ${Number(
                            hotspot.predicted_accidents_2025
                        ).toFixed(1)}
                    </div>

                    <div style="
                        margin-top:5px;
                        font-size:12px;
                        color:#666;
                    ">
                        AI-predicted accident count for
                        this location.
                    </div>
                </div>
            `
            : `
                <div style="
                    margin-top:6px;
                    font-size:12px;
                    color:#666;
                ">
                    Prediction data unavailable.
                </div>
            `
        }

    </div>
`);


            // ------------------------------------------------
            // KEEP BOTH LAYERS TOGETHER
            // ------------------------------------------------

            riskHotspotMarkers.push(
                marker
            );

            riskHotspotMarkers.push(
                riskCircle
            );

        }
    );


    console.log(
    "Displayed risk hotspots:",
    hotspots.length
);
}
// ============================================================
// ROUTING
// ============================================================

async function getRoutes() {

    if (!selectedDestination) {

        alert(
            "Please select a destination first."
        );

        return;

    }


    // --------------------------------------------------------
    // Determine start
    // --------------------------------------------------------

    if (!selectedStart) {

        if (currentLocation) {

            selectedStart = {

                lat:
                    currentLocation.lat,

                lon:
                    currentLocation.lon,

                displayName:
                    "Current location"

            };

        } else {

            alert(
                "Please select a starting location or use your current location."
            );

            return;

        }

    }


    const sourceLat =
        Number(selectedStart.lat);

    const sourceLon =
        Number(selectedStart.lon);

    const destinationLat =
        Number(selectedDestination.lat);

    const destinationLon =
        Number(selectedDestination.lon);


    if (
        !Number.isFinite(sourceLat) ||
        !Number.isFinite(sourceLon) ||
        !Number.isFinite(destinationLat) ||
        !Number.isFinite(destinationLon)
    ) {

        alert(
            "Invalid start or destination coordinates."
        );

        return;

    }


    console.log(
        "REQUESTING ROUTE:"
    );

    console.log(
        "Source:",
        sourceLat,
        sourceLon
    );

    console.log(
        "Destination:",
        destinationLat,
        destinationLon
    );


    setRouteButtonLoading(
        true
    );


    try {

        const response =
            await fetch(
                `${BACKEND_URL}/route`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body: JSON.stringify({

                        source_lat:
                            sourceLat,

                        source_lon:
                            sourceLon,

                        destination_lat:
                            destinationLat,

                        destination_lon:
                            destinationLon

                    })

                }
            );


        const text =
            await response.text();


        let data = null;

        try {

            data =
                JSON.parse(text);

        } catch (_) {

            data = null;

        }


        if (!response.ok) {

            console.error(
                "Backend route error:",
                response.status,
                text
            );

            throw new Error(
                `Backend error ${response.status}: ${text}`
            );

        }


        console.log(
            "ROUTE RESPONSE:",
            data
        );


        currentRoutes = data;

console.log("Backend route data:", data);

drawRoutes(data);

updateRouteCards(data);

// ------------------------------------------------
// SELECT SAFEST ROUTE
// ------------------------------------------------
if (data.safest_route) {
    selectedRoute = data.safest_route;
    selectedRouteType = "safest";
} else if (data.safer_route) {
    selectedRoute = data.safer_route;
    selectedRouteType = "safest";
} else if (data.fastest_route) {
    selectedRoute = data.fastest_route;
    selectedRouteType = "fastest";
} else if (data.shortest_route) {
    selectedRoute = data.shortest_route;
    selectedRouteType = "shortest";
}

console.log(
    "Selected route:",
    selectedRouteType,
    selectedRoute
);

        
        currentRoutes = data;

console.log(
    "Backend route data:",
    data
);

// --------------------------------------------------------
// SELECT SAFEST ROUTE BY DEFAULT
// --------------------------------------------------------

if (currentRoutes.safest_route) {

    selectRoute(
        currentRoutes.safest_route,
        "safest_route"
    );

    console.log(
        "Default route selected: SAFEST",
        currentRoutes.safest_route
    );

} else if (currentRoutes.safer_route) {

    selectRoute(
        currentRoutes.safer_route,
        "safest_route"
    );

    console.log(
        "Default route selected: SAFEST",
        currentRoutes.safer_route
    );

} else if (currentRoutes.fastest_route) {

    selectRoute(
        currentRoutes.fastest_route,
        "fastest_route"
    );

    console.log(
        "Default route selected: FASTEST"
    );

} else if (currentRoutes.shortest_route) {

    selectRoute(
        currentRoutes.shortest_route,
        "shortest_route"
    );

    console.log(
        "Default route selected: SHORTEST"
    );

}

// --------------------------------------------------------
// SHOW ROUTES
// --------------------------------------------------------

showRoutesPanel();

updateRouteRecommendation(
    currentRoutes
);

showSnappedRouteMarkers(
    data
);


    } catch (error) {

        console.error(
            "Route calculation failed:",
            error
        );

        alert(
            error.message ||
            "Unable to calculate route."
        );

    } finally {

        setRouteButtonLoading(
            false
        );

    }

}

async function findSaferRoute() {

    console.log(
        "Find Safer Routes clicked"
    );


    // --------------------------------------------------------
    // Destination check
    // --------------------------------------------------------

    if (!selectedDestination) {

        alert(
            "Please select a destination first."
        );

        return;

    }


    // --------------------------------------------------------
    // Start location check
    // --------------------------------------------------------

    if (!selectedStart) {

        if (currentLocation) {

            selectedStart = {

                lat:
                    currentLocation.lat,

                lon:
                    currentLocation.lon,

                displayName:
                    "Current location"

            };

        } else {

            alert(
                "Please select a starting location or use Current Location."
            );

            return;

        }

    }


    // --------------------------------------------------------
    // Calculate routes
    // --------------------------------------------------------

    await getRoutes();


    // --------------------------------------------------------
    // Check result
    // --------------------------------------------------------

    if (
        !currentRoutes ||
        !currentRoutes.safest_route
    ) {

        alert(
            "No safer route is available for this trip."
        );

        return;

    }


    // --------------------------------------------------------
    // Select safer route
    // --------------------------------------------------------

    selectRoute(
        currentRoutes.safest_route,
        "safest_route"
    );


    // --------------------------------------------------------
    // Zoom to safer route
    // --------------------------------------------------------

    if (
        safestRouteLayer &&
        map
    ) {

        const bounds =
            safestRouteLayer.getBounds();

        if (bounds.isValid()) {

            map.fitBounds(
                bounds,
                {
                    padding: [50, 50]
                }
            );

        }

    }


    // --------------------------------------------------------
    // Update recommendation
    // --------------------------------------------------------

    updateRouteRecommendation(
        currentRoutes
    );


    // --------------------------------------------------------
    // Show routes
    // --------------------------------------------------------

    showRoutesPanel();


    console.log(
        "Safer route selected:",
        currentRoutes.safest_route
    );

}
// ============================================================
// NORMALIZE ROUTE RESPONSE
// ============================================================

function normalizeRoutesResponse(
    data
) {

    if (!data) {
        return null;
    }

    const shortest =
        data.shortest_route ||
        data.shortest ||
        data.routes?.shortest ||
        null;

    const fastest =
        data.fastest_route ||
        data.fastest ||
        data.routes?.fastest ||
        null;

    const safest =
        data.safest_route ||
        data.safer_route ||
        data.safest ||
        data.routes?.safest ||
        null;


    return {

        shortest_route:
            normalizeSingleRoute(
                shortest,
                "shortest"
            ),

        fastest_route:
            normalizeSingleRoute(
                fastest,
                "fastest"
            ),

        safest_route:
            normalizeSingleRoute(
                safest,
                "safest"
            )

    };

}


function normalizeSingleRoute(
    route,
    type
) {

    if (!route) {
        return null;
    }


    // --------------------------------------------------------
    // DISTANCE
    // --------------------------------------------------------

    let distanceKm =
        Number(
            route.distance_km ??
            route.total_distance_km ??
            route.distance ??
            route.total_distance ??
            NaN
        );


    let distanceM =
        Number(
            route.distance_m ??
            route.total_distance_m ??
            route.network_distance_m ??
            route.graph_distance_m ??
            NaN
        );


    // If only metres are available
    if (
        !Number.isFinite(distanceKm) &&
        Number.isFinite(distanceM)
    ) {

        distanceKm =
            distanceM / 1000;

    }


    // If only km are available
    if (
        !Number.isFinite(distanceM) &&
        Number.isFinite(distanceKm)
    ) {

        distanceM =
            distanceKm * 1000;

    }


    // --------------------------------------------------------
    // ETA
    // --------------------------------------------------------

    let etaMinutes =
        Number(
            route.eta_minutes ??
            route.duration_minutes ??
            route.travel_time_minutes ??
            route.eta ??
            route.duration ??
            route.travel_time ??
            NaN
        );


    // --------------------------------------------------------
    // Return normalized route
    // --------------------------------------------------------

    return {

        ...route,

        route_type:
            route.route_type ||
            type,

        distance_km:
            distanceKm,

        distance_m:
            distanceM,

        eta_minutes:
            etaMinutes,

        risk_score:
            Number(
                route.risk_score ??
                route.average_risk ??
                route.max_risk ??
                route.accident_risk_score ??
                0
            )

    };

}

function hasAnyRoute(routes) {

    return Boolean(
        routes &&
        (
            routes.shortest_route ||
            routes.fastest_route ||
            routes.safest_route
        )
    );

}

// ============================================================
// CLEAR ROUTE LAYERS
// ============================================================

function clearRouteLayers() {
    if (!map) {
        return;
    }

    if (shortestRouteLayer) {
        map.removeLayer(shortestRouteLayer);
        shortestRouteLayer = null;
    }

    if (fastestRouteLayer) {
        map.removeLayer(fastestRouteLayer);
        fastestRouteLayer = null;
    }

    if (safestRouteLayer) {
        map.removeLayer(safestRouteLayer);
        safestRouteLayer = null;
    }

    console.log("Previous route layers cleared.");
}
// ============================================================
// ROUTE DRAWING
// ============================================================

function drawRoutes(data) {
    clearRouteLayers();

    if (!data) {
        console.warn("No route data to draw.");
        return;
    }

    const shortest = data.shortest_route;
    const fastest = data.fastest_route;
    const safest =
        data.safest_route ||
        data.safer_route;

    console.log("Drawing routes:", {
        shortest,
        fastest,
        safest
    });

    // ------------------------------------------------
    // SHORTEST - BLUE
    // ------------------------------------------------
    if (shortest) {
        const coordinates =
            getRouteCoordinates(shortest);

        console.log(
            "Shortest coordinates:",
            coordinates.length
        );

        if (coordinates.length > 1) {
            shortestRouteLayer =
                L.polyline(
                    coordinates,
                    {
                        color: "#2563eb",
                        weight: 6,
                        opacity: 0.55,
                        lineCap: "round",
                        lineJoin: "round"
                    }
                ).addTo(map);
        }
    }

    // ------------------------------------------------
    // FASTEST - ORANGE
    // ------------------------------------------------
    if (fastest) {
        const coordinates =
            getRouteCoordinates(fastest);

        console.log(
            "Fastest coordinates:",
            coordinates.length
        );

        if (coordinates.length > 1) {
            fastestRouteLayer =
                L.polyline(
                    coordinates,
                    {
                        color: "#f59e0b",
                        weight: 5,
                        opacity: 0.65,
                        dashArray: "10 8",
                        lineCap: "round",
                        lineJoin: "round"
                    }
                ).addTo(map);
        }
    }

    // ------------------------------------------------
    // SAFEST - GREEN
    // ------------------------------------------------
    if (safest) {
        const coordinates =
            getRouteCoordinates(safest);

        console.log(
            "Safest coordinates:",
            coordinates.length
        );

        if (coordinates.length > 1) {
            safestRouteLayer =
                L.polyline(
                    coordinates,
                    {
                        color: "#16a34a",
                        weight: 8,
                        opacity: 0.95,
                        lineCap: "round",
                        lineJoin: "round"
                    }
                ).addTo(map);
        }
    }

    // ------------------------------------------------
    // FIT MAP TO THE ACTUAL ROUTE
    // ------------------------------------------------
    const selected =
        safest ||
        fastest ||
        shortest;

    const selectedCoordinates =
        getRouteCoordinates(selected);

    if (selectedCoordinates.length > 1) {
        const bounds =
            L.latLngBounds(selectedCoordinates);

        map.fitBounds(
            bounds,
            {
                padding: [100, 100],
                maxZoom: 16
            }
        );
    }

    // ------------------------------------------------
    // LOG ROUTE INFORMATION
    // ------------------------------------------------
    console.log(
        "Route drawing complete.",
        {
            shortestPoints:
                shortest
                    ? getRouteCoordinates(shortest).length
                    : 0,

            fastestPoints:
                fastest
                    ? getRouteCoordinates(fastest).length
                    : 0,

            safestPoints:
                safest
                    ? getRouteCoordinates(safest).length
                    : 0
        }
    );
}


function getRouteCoordinates(
    route
) {

    if (!route) {
        return [];
    }


    const raw =
        route.coordinates ||
        route.route_coordinates ||
        route.geometry ||
        route.path_coordinates ||
        route.points ||
        route.path ||
        [];


    if (
        !Array.isArray(raw)
    ) {

        return [];

    }


    return raw
        .map(
            point => {

                if (
                    Array.isArray(point) &&
                    point.length >= 2
                ) {

                    const a =
                        Number(point[0]);

                    const b =
                        Number(point[1]);


                    if (
                        Math.abs(a) <= 90 &&
                        Math.abs(b) <= 180
                    ) {

                        return [a, b];

                    }

                    return [b, a];

                }


                if (
                    point &&
                    typeof point ===
                        "object"
                ) {

                    const lat =
                        Number(
                            point.lat ??
                            point.latitude
                        );

                    const lon =
                        Number(
                            point.lon ??
                            point.lng ??
                            point.longitude
                        );


                    if (
                        Number.isFinite(lat) &&
                        Number.isFinite(lon)
                    ) {

                        return [lat, lon];

                    }

                }

                return null;

            }
        )
        .filter(Boolean);

}


function removeRouteLayers() {

    const layers = [

        shortestRouteLayer,

        fastestRouteLayer,

        safestRouteLayer

    ];


    layers.forEach(
        layer => {

            if (
                layer &&
                map &&
                map.hasLayer(layer)
            ) {

                map.removeLayer(
                    layer
                );

            }

        }
    );


    shortestRouteLayer =
        null;

    fastestRouteLayer =
        null;

    safestRouteLayer =
        null;

}


// ============================================================
// FIT ROUTES
// ============================================================

function fitRoutesToMap(
    routes
) {

    if (!map) {
        return;
    }


    const bounds =
        L.latLngBounds([]);


    [
        routes.shortest_route,

        routes.fastest_route,

        routes.safest_route

    ].forEach(
        route => {

            if (!route) {
                return;
            }

            const coordinates =
                getRouteCoordinates(
                    route
                );

            coordinates.forEach(
                point => {

                    bounds.extend(
                        point
                    );

                }
            );

        }
    );


    if (startMarker) {

        bounds.extend(
            startMarker.getLatLng()
        );

    }


    if (destinationMarker) {

        bounds.extend(
            destinationMarker.getLatLng()
        );

    }


    if (bounds.isValid()) {

        map.fitBounds(
            bounds,
            {
                padding: [50, 50]
            }
        );

    }

}


// ============================================================
// ROUTE CARDS
// ============================================================

function updateRouteCards(routes) {
    if (!routes) {
        console.warn("No routes available for route cards.");
        return;
    }

    const routeDefinitions = [
        {
            key: "shortest_route",
            title: "Shortest",
            icon: "📍"
        },
        {
            key: "fastest_route",
            title: "Fastest",
            icon: "⚡"
        },
        {
            key: "safest_route",
            title: "Safer",
            icon: "🛡️"
        }
    ];

    const availableRoutes = routeDefinitions
        .map(definition => ({
            ...definition,
            route: routes[definition.key]
        }))
        .filter(item => item.route);

    if (!window.dom?.routesContainer) {
        console.warn("routesContainer not found.");
        return;
    }

    window.dom.routesContainer.innerHTML = "";

    availableRoutes.forEach(item => {
        const route = item.route;

        const distanceKm = Number(
            route.distance_km ??
            route.total_distance_km ??
            route.distance ??
            0
        );

        const distanceM = Number(
            route.distance_m ??
            route.total_distance_m ??
            route.network_distance_m ??
            0
        );

        // IMPORTANT:
        // Calculate ETA from the selected transport mode.
        const etaMinutes = calculateTransportETA(
            distanceKm,
            selectedTransportMode
        );

        const riskScore = Number(
            route.risk_score ??
            route.accident_risk_score ??
            route.risk ??
            0
        );

        const riskLevel =
            route.risk_level ??
            getRiskLevel(riskScore);

            const card = document.createElement("div");

card.className = "route-card";

card.dataset.routeType =
    item.key;

        card.innerHTML = `
            <div class="route-card-header">
                <div class="route-card-title">
                    <span>${item.icon}</span>
                    <span>${item.title}</span>
                </div>
            </div>

            <div class="route-card-details">

                <div class="route-detail">
                    <span class="route-detail-label">
                        Distance
                    </span>

                    <span class="route-detail-value">
                        ${formatDistance(distanceKm, distanceM)}
                    </span>
                </div>

                <div class="route-detail">
                    <span class="route-detail-label">
                        ETA
                    </span>

                    <span class="route-detail-value">
                        ${formatTransportETA(etaMinutes)}
                    </span>
                </div>

                <div class="route-detail">
                    <span class="route-detail-label">
                        Risk
                    </span>

                    <span class="route-detail-value">
                        ${Math.round(riskScore)}/100
                    </span>
                </div>

                <div class="route-detail">
                    <span class="route-detail-label">
                        Level
                    </span>

                    <span class="route-detail-value">
                        ${escapeHtml(riskLevel)}
                    </span>
                </div>

            </div>
        `;

        card.addEventListener("click", () => {
            selectRoute(route, item.key);
        });

        window.dom.routesContainer.appendChild(card);
    });

    console.log(
        "Route cards updated for transport mode:",
        selectedTransportMode
    );
}
// ============================================================
// ROUTE SELECTION
// ============================================================


function selectRoute(
    route,
    type
) {

    if (!route) {
        return;
    }


    selectedRoute =
        route;

    selectedRouteType =
        type;


    highlightSelectedRoute();

    highlightSelectedRouteCard();

    updateRouteSummary(
        route
    );

}


function highlightSelectedRoute() {

    if (!map) {
        return;
    }


    const routeLayers = {

        shortest_route:
            shortestRouteLayer,

        fastest_route:
            fastestRouteLayer,

        safest_route:
            safestRouteLayer

    };


    Object.entries(
        routeLayers
    ).forEach(
        ([type, layer]) => {

            if (!layer) {
                return;
            }


            if (
                type ===
                selectedRouteType
            ) {

                layer.setStyle({

                    weight: 9,

                    opacity: 1

                });

            } else {

                layer.setStyle({

                    weight: 5,

                    opacity: 0.45

                });

            }

        }
    );

}


function highlightSelectedRouteCard() {

    const container =
        window.dom.routesContainer;

    if (!container) {
        return;
    }


    container
        .querySelectorAll(
            ".route-card"
        )
        .forEach(
            card => {

                card.classList.toggle(
                    "selected",
                    card.dataset.routeType ===
                        selectedRouteType
                );

            }
        );

}


// ============================================================
// ROUTE SUMMARY
// ============================================================

function updateRouteSummary(route) {
    if (!route) {
        console.warn("No selected route for summary.");
        return;
    }

    console.log("Updating route summary:", route);

    const distanceKm = Number(
        route.distance_km ??
        route.total_distance_km ??
        route.distance ??
        0
    );

    const distanceM = Number(
        route.distance_m ??
        route.total_distance_m ??
        route.network_distance_m ??
        0
    );

    // Calculate ETA based on selected transport mode
    const etaMinutes = calculateTransportETA(
        distanceKm,
        selectedTransportMode
    );

    console.log("SUMMARY VALUES:", {
        distanceKm,
        distanceM,
        etaMinutes,
        transportMode: selectedTransportMode
    });

    if (window.dom?.distance) {
        window.dom.distance.textContent =
            formatDistance(distanceKm, distanceM);
    }

    if (window.dom?.duration) {
        window.dom.duration.textContent =
            formatTransportETA(etaMinutes);
    }

    updateRiskCard(route);
    updateRouteSafetyExplanation(route);
}
function updateRiskCard(
    route
) {

    const score =
        getRiskScore(
            route
        );

    const level =
        getRiskLevel(
            score
        );


    if (window.dom.riskScore) {

        window.dom.riskScore.textContent =
            score.toFixed(0);

    }


    if (window.dom.riskLevel) {

        window.dom.riskLevel.textContent =
            level;

    }

}

function updateRouteSafetyExplanation(route) {

    if (!route) {
        return;
    }

    const score = getRiskScore(route);

    const level = getRiskLevel(score);

    const distanceKm = Number(
        route.distance_km ??
        route.total_distance_km ??
        route.distance ??
        0
    );

    let icon = "🟢";
    let title = "This route has relatively low accident risk.";
    let message =
        "The selected route has a comparatively lower modeled accident risk.";

    if (score >= 60) {

        icon = "🔴";

        title =
            "This route has high accident risk.";

        message =
            "This route contains areas with higher modeled accident risk. Consider the safer route if the extra travel time is acceptable.";

    } else if (score >= 30) {

        icon = "🟡";

        title =
            "This route has moderate accident risk.";

        message =
            "This route has some elevated-risk areas. Stay alert and consider the safer alternative.";
    }

    let panel =
        document.getElementById(
            "routeSafetyExplanation"
        );

    if (!panel) {

        panel =
            document.createElement("div");

        panel.id =
            "routeSafetyExplanation";

        panel.className =
            "route-safety-explanation";

        const routeArea =
    document.getElementById(
        "routesContainer"
    );

if (routeArea) {
    routeArea.parentNode.insertBefore(
        panel,
        routeArea
    );
}
    }

    panel.innerHTML = `
        <div class="route-safety-title">
            🧠 Why this route?
        </div>

        <div class="route-safety-main">
            <span class="route-safety-icon">
                ${icon}
            </span>

            <div>
                <strong>
                    ${escapeHtml(title)}
                </strong>

                <div class="route-safety-score">
                    Risk score:
                    <strong>
                        ${Number(score).toFixed(0)}/100
                    </strong>
                </div>
            </div>
        </div>

        <div class="route-safety-message">
            ${escapeHtml(message)}
        </div>

        <div class="route-safety-distance">
            Route distance:
            <strong>
                ${distanceKm.toFixed(1)} km
            </strong>
        </div>
    `;
}
// ============================================================
// RECOMMENDATION
// ============================================================

function updateRouteRecommendation(
    routes
) {

    const element =
        window.dom.routeRecommendation;

    if (!element) {
        return;
    }


    const shortest =
        routes.shortest_route;

    const fastest =
        routes.fastest_route;

    const safest =
        routes.safest_route;


    if (!safest) {

        element.textContent =
            "No safer route is available for this trip.";

        return;

    }


    const safestRisk =
        getRiskScore(
            safest
        );


    const fastestRisk =
        fastest
            ? getRiskScore(
                fastest
            )
            : null;


    const shortestRisk =
        shortest
            ? getRiskScore(
                shortest
            )
            : null;


    if (
        fastest &&
        safestRisk + 10 <
            fastestRisk
    ) {

        element.innerHTML =
            `
                <strong>Recommended:</strong>
                Safer route selected.
                It has a significantly lower
                predicted accident risk than
                the fastest route.
            `;

        return;

    }


    if (
        shortest &&
        safestRisk + 10 <
            shortestRisk
    ) {

        element.innerHTML =
            `
                <strong>Recommended:</strong>
                Safer route selected.
                It has a lower predicted accident
                risk than the shortest route.
            `;

        return;

    }


    element.innerHTML =
        `
            <strong>Recommendation:</strong>
            The available routes have similar
            predicted risk. The safer route is
            selected as the default.
        `;

}


// ============================================================
// ROUTE BUTTON STATE
// ============================================================

function setRouteButtonLoading(
    loading
) {

    const buttons = [

    window.dom.findRoutesBtn,

    window.dom.searchRouteBtn,

    window.dom.searchBtn

];


    buttons.forEach(
        button => {

            if (!button) {
                return;
            }


            button.disabled =
                loading;


            if (loading) {

                button.dataset.oldText =
                    button.textContent;

                button.textContent =
                    "Finding routes...";

            } else {

                if (
                    button.dataset.oldText
                ) {

                    button.textContent =
                        button.dataset.oldText;

                }

            }

        }
    );

}


// ============================================================
// ROUTES PANEL
// ============================================================

function showRoutesPanel() {

    const container =
        window.dom.routesContainer;

    if (container) {

        container.style.display =
            "block";

    }

}


function clearRoutes() {

    removeRouteLayers();


    currentRoutes =
        null;

    selectedRoute =
        null;

    selectedRouteType =
        null;


    if (window.dom.routesContainer) {

        window.dom.routesContainer.innerHTML =
            "";

    }


    if (window.dom.routeRecommendation) {

        window.dom.routeRecommendation.innerHTML =
            "";

    }


    if (window.dom.distance) {

        window.dom.distance.textContent =
            "--";

    }


    if (window.dom.duration) {

        window.dom.duration.textContent =
            "--";

    }


    if (destinationMarker && map) {

        map.removeLayer(
            destinationMarker
        );

        destinationMarker =
            null;

    }


    if (startMarker && map) {

        map.removeLayer(
            startMarker
        );

        startMarker =
            null;

    }

}


// ============================================================
// SNAPPED MARKERS FROM BACKEND
// ============================================================

function showSnappedRouteMarkers(
    data
) {

    if (!map || !data) {
        return;
    }


    const source =
        data.source_snap ||
        data.source_snapped ||
        null;

    const destination =
        data.destination_snap ||
        data.destination_snapped ||
        null;


    if (
        source &&
        Number.isFinite(
            Number(source.latitude)
        ) &&
        Number.isFinite(
            Number(source.longitude)
        )
    ) {

        console.log(
            "Backend source snap:",
            source
        );

    }


    if (
        destination &&
        Number.isFinite(
            Number(destination.latitude)
        ) &&
        Number.isFinite(
            Number(destination.longitude)
        )
    ) {

        console.log(
            "Backend destination snap:",
            destination
        );

    }

}


// ============================================================
// START JOURNEY
// ============================================================

function startDriving() {

    if (!currentRoutes) {

        alert(
            "Please calculate a route first."
        );

        return;

    }


    if (!selectedRoute) {

        alert(
            "Please select a route first."
        );

        return;

    }


    // Start journey mode
drivingMode = true;

// Start post-trip safety report tracking
startTripReportTracking();


    // Hide route cards while driving
    if (window.dom.routesContainer) {

        window.dom.routesContainer.style.display =
            "none";

    }


    // Start button state
    if (window.dom.startJourneyBtn) {

        window.dom.startJourneyBtn.textContent =
            "Journey Started";

        window.dom.startJourneyBtn.disabled =
            true;

        window.dom.startJourneyBtn.classList.add(
            "journey-active"
        );

    }


    // Show Stop Journey button
    if (window.dom.stopJourneyBtn) {

        window.dom.stopJourneyBtn.style.display =
            "block";

        window.dom.stopJourneyBtn.disabled =
            false;

    }


    highlightSelectedRoute();


    // Start GPS tracking
    startLiveLocationTracking();


    // Update risk immediately if location already exists
    if (currentLocation) {

        updateLiveRisk(
            currentLocation.lat,
            currentLocation.lon
        );

    }


    console.log(
        "Driving mode started"
    );

}

function stopJourney() {

    console.log(
        "Stopping journey..."
    );

    // Generate post-trip safety report
    // BEFORE journey state is reset.
    showPostTripSafetyReport();

    // Exit driving mode
    drivingMode = false;

    // Stop GPS watcher
    stopLiveLocationTracking();

    // Remove live risk marker
    updateLiveRiskMarker(null);

    // Reset Start Journey button
    if (window.dom.startJourneyBtn) {

        window.dom.startJourneyBtn.textContent =
            "Start Journey";

        window.dom.startJourneyBtn.disabled =
            false;

        window.dom.startJourneyBtn.classList.remove(
            "journey-active"
        );

    }

    // Hide Stop Journey button
    if (window.dom.stopJourneyBtn) {

        window.dom.stopJourneyBtn.style.display =
            "none";

        window.dom.stopJourneyBtn.disabled =
            true;

    }

    // Show routes again
    if (window.dom.routesContainer) {

        window.dom.routesContainer.style.display =
            "block";

    }

    // Restore selected route highlighting
    highlightSelectedRoute();

    console.log(
        "Journey stopped"
    );

}
// ============================================================
// LIVE GPS TRACKING
// ============================================================

function startLiveLocationTracking() {

    if (
        !navigator.geolocation
    ) {

        return;

    }


    if (watchId !== null) {

        return;

    }


    watchId =
        navigator.geolocation.watchPosition(

            position => {

                const lat =
                    position.coords.latitude;

                const lon =
                    position.coords.longitude;

                const heading =
                    position.coords.heading;

                const accuracy =
                    position.coords.accuracy;


                currentLocation = {

                    lat,

                    lon,

                    accuracy,

                    heading

                };


                if (
                    drivingMode
                ) {

                    updateUserMarker(
                        lat,
                        lon,
                        heading
                    );

                    updateDrivingPosition(
                        lat,
                        lon
                    );

                    updateLiveRisk(
                        lat,
                        lon
                    );

                } else {

                    updateUserMarker(
                        lat,
                        lon,
                        heading
                    );

                }

            },

            error => {

                console.error(
                    "Live GPS error:",
                    error
                );

            },

            {

                enableHighAccuracy: true,

                timeout: 15000,

                maximumAge: 3000

            }

        );

}


function stopLiveLocationTracking() {

    if (watchId !== null) {

        navigator.geolocation.clearWatch(
            watchId
        );

        watchId =
            null;

    }

}
// ============================================================
// POST-TRIP SAFETY REPORT
// ============================================================

function startTripReportTracking() {

    tripStartTime = Date.now();
    tripEndTime = null;

    tripRiskSamples = [];

    tripHighRiskCount = 0;

    tripHighestRisk = 0;

    tripRiskLocations = new Set();

    console.log(
        "Trip safety report tracking started."
    );
}


function recordTripRisk(data) {

    if (!data || !drivingMode) {
        return;
    }

    const risk = Number(
        data.risk_score ??
        data.road_risk_score ??
        data.accident_risk_score ??
        0
    );

    if (!Number.isFinite(risk)) {
        return;
    }

    const safeRisk = Math.max(
        0,
        Math.min(100, risk)
    );

    tripRiskSamples.push(
        safeRisk
    );

    if (safeRisk > tripHighestRisk) {

        tripHighestRisk =
            safeRisk;

    }

    if (safeRisk >= 60) {

        tripHighRiskCount++;

        const locationName =
            data.risk_location?.location_name ||
            data.road_name ||
            "High-risk area";

        tripRiskLocations.add(
            String(locationName)
        );

    }

    // Prevent unlimited memory growth.
    if (
        tripRiskSamples.length > 5000
    ) {

        tripRiskSamples =
            tripRiskSamples.slice(-5000);

    }

}


function formatTripDuration(
    milliseconds
) {

    const totalMinutes =
        Math.max(
            0,
            Math.round(
                milliseconds / 60000
            )
        );

    const hours =
        Math.floor(
            totalMinutes / 60
        );

    const minutes =
        totalMinutes % 60;

    if (hours > 0) {

        return `${hours}h ${minutes}m`;

    }

    return `${minutes} min`;
}


function showPostTripSafetyReport() {

    if (!tripStartTime) {

        console.warn(
            "Trip report cannot be generated: no trip start time."
        );

        return;

    }

    tripEndTime =
        Date.now();

    const duration =
        tripEndTime -
        tripStartTime;


    const hasRiskSamples =
    tripRiskSamples.length > 0;

const averageRisk =
    hasRiskSamples
        ? tripRiskSamples.reduce(
            (sum, value) =>
                sum + value,
            0
        ) / tripRiskSamples.length
        : null;

const highestRisk =
    hasRiskSamples
        ? tripHighestRisk
        : null;


    const highRiskCount =
        tripRiskLocations.size;


    // --------------------------------------------------------
    // DISTANCE
    // --------------------------------------------------------

    const route =
        selectedRoute ||
        currentRoutes?.safest_route ||
        currentRoutes?.fastest_route ||
        currentRoutes?.shortest_route;


    const distanceKm =
        Number(
            route?.distance_km ??
            route?.total_distance_km ??
            route?.distance ??
            0
        );


    const distanceText =
        Number.isFinite(distanceKm) &&
        distanceKm > 0
            ? `${distanceKm.toFixed(1)} km`
            : "N/A";


    // --------------------------------------------------------
    // ASSESSMENT
    // --------------------------------------------------------

    let assessment =
    "ℹ️ Journey Completed";

let details =
    "No live risk samples were collected during this journey. Start driving and allow GPS updates for a meaningful safety report.";

if (hasRiskSamples) {

    assessment =
        "🟢 Relatively Safe Journey";

    details =
        "Your journey stayed within relatively low modeled accident-risk levels.";

    if (
        highestRisk >= 60 ||
        averageRisk >= 60
    ) {

        assessment =
            "🔴 High-Risk Journey";

        details =
            "Your journey encountered areas with high modeled accident risk. Review the route and consider safer alternatives for future trips.";

    } else if (
        highestRisk >= 30 ||
        averageRisk >= 30
    ) {

        assessment =
            "🟡 Moderate-Risk Journey";

        details =
            "Your journey encountered some elevated-risk road conditions. Stay alert and consider the safer route when practical.";
    }
}

    // --------------------------------------------------------
    // FIND REPORT ELEMENTS
    // --------------------------------------------------------

    const report =
        document.getElementById(
            "tripReport"
        );

    const distanceElement =
        document.getElementById(
            "tripReportDistance"
        );

    const durationElement =
        document.getElementById(
            "tripReportDuration"
        );

    const averageElement =
        document.getElementById(
            "tripReportAverageRisk"
        );

    const highestElement =
        document.getElementById(
            "tripReportHighestRisk"
        );

    const countElement =
        document.getElementById(
            "tripReportHighRiskCount"
        );

    const assessmentElement =
        document.getElementById(
            "tripReportAssessment"
        );

    const detailsElement =
        document.getElementById(
            "tripReportDetails"
        );


    if (!report) {

        console.warn(
            "Trip report element #tripReport was not found."
        );

        return;

    }


    // --------------------------------------------------------
    // UPDATE REPORT
    // --------------------------------------------------------

    if (distanceElement) {

        distanceElement.textContent =
            distanceText;

    }


    if (durationElement) {

        durationElement.textContent =
            formatTripDuration(
                duration
            );

    }


    if (averageElement) {
    averageElement.textContent =
        hasRiskSamples
            ? `${averageRisk.toFixed(0)}/100`
            : "No data";
}

if (highestElement) {
    highestElement.textContent =
        hasRiskSamples
            ? `${highestRisk.toFixed(0)}/100`
            : "No data";
}


    if (countElement) {

        countElement.textContent =
            String(highRiskCount);

    }


    if (assessmentElement) {

        assessmentElement.textContent =
            assessment;


        if (!hasRiskSamples) {

    assessmentElement.style.background =
        "#f3f4f6";

    assessmentElement.style.color =
        "#374151";

} else if (
    highestRisk >= 60 ||
    averageRisk >= 60
) {

    assessmentElement.style.background =
        "#fef2f2";

    assessmentElement.style.color =
        "#b91c1c";

} else if (
    highestRisk >= 30 ||
    averageRisk >= 30
) {

    assessmentElement.style.background =
        "#fffbeb";

    assessmentElement.style.color =
        "#92400e";

} else {

    assessmentElement.style.background =
        "#ecfdf5";

    assessmentElement.style.color =
        "#166534";
}

    }


    if (detailsElement) {

        detailsElement.textContent =
            details;

    }


    // --------------------------------------------------------
    // SHOW REPORT
    // --------------------------------------------------------

    report.style.display =
        "block";


    console.log(
        "POST-TRIP SAFETY REPORT:",
        {
            distanceKm,
            durationMs: duration,
            averageRisk,
            highestRisk,
            highRiskCount,
            riskLocations:
                Array.from(
                    tripRiskLocations
                )
        }
    );

}


function closePostTripSafetyReport() {

    const report =
        document.getElementById(
            "tripReport"
        );

    if (report) {

        report.style.display =
            "none";

    }

}

function getRemainingRouteDistance(
    lat,
    lon,
    route
) {

    if (!route) {
        return null;
    }

    const coordinates =
        getRouteCoordinates(route);

    if (
        !Array.isArray(coordinates) ||
        coordinates.length < 2
    ) {

        return null;

    }

    // --------------------------------------------------------
    // Find the closest point on the route
    // --------------------------------------------------------

    let closestIndex = 0;

    let closestDistance =
        Infinity;

    for (
        let i = 0;
        i < coordinates.length;
        i++
    ) {

        const point =
            coordinates[i];

        const distance =
            haversineDistance(
                lat,
                lon,
                point[0],
                point[1]
            );

        if (
            distance <
            closestDistance
        ) {

            closestDistance =
                distance;

            closestIndex =
                i;

        }

    }

    // --------------------------------------------------------
    // Calculate distance from nearest route point
    // to the destination along the route
    // --------------------------------------------------------

    let remainingMeters = 0;

    for (
        let i = closestIndex;
        i < coordinates.length - 1;
        i++
    ) {

        const current =
            coordinates[i];

        const next =
            coordinates[i + 1];

        remainingMeters +=
            haversineDistance(
                current[0],
                current[1],
                next[0],
                next[1]
            );

    }

    return {

        meters:
            remainingMeters,

        km:
            remainingMeters / 1000,

        closestIndex,

        distanceFromRoute:
            closestDistance

    };

}
// ============================================================
// DRIVING POSITION
// ============================================================
function updateDrivingPosition(
    lat,
    lon
) {

    if (!selectedDestination) {
        return;
    }

    if (!selectedRoute) {
        return;
    }

    // --------------------------------------------------------
    // Calculate remaining distance along the actual route
    // --------------------------------------------------------

    const routeProgress =
        getRemainingRouteDistance(
            lat,
            lon,
            selectedRoute
        );

    if (!routeProgress) {

        console.warn(
            "Could not calculate route progress."
        );

        return;
    }

    const remainingDistanceKm =
        routeProgress.km;

    const remainingDistanceM =
        routeProgress.meters;

    // --------------------------------------------------------
    // Calculate ETA based on transport mode
    // --------------------------------------------------------

    const estimatedMinutes =
        calculateTransportETA(
            remainingDistanceKm,
            selectedTransportMode
        );

    console.log(
        "NAVIGATION UPDATE:",
        {
            mode:
                selectedTransportMode,

            remainingDistanceKm:
                remainingDistanceKm,

            remainingDistanceM:
                remainingDistanceM,

            etaMinutes:
                estimatedMinutes,

            distanceFromRoute:
                routeProgress.distanceFromRoute
        }
    );

    // --------------------------------------------------------
    // Update distance
    // --------------------------------------------------------

    if (window.dom.distance) {

        window.dom.distance.textContent =
            formatDistance(
                remainingDistanceKm,
                remainingDistanceM
            );

    }

    // --------------------------------------------------------
    // Update ETA
    // --------------------------------------------------------

    if (window.dom.duration) {

        window.dom.duration.textContent =
            formatTransportETA(
                estimatedMinutes
            );

    }

    // --------------------------------------------------------
    // Keep map centered on user
    // --------------------------------------------------------

    if (map) {

        map.panTo(
            [lat, lon],
            {
                animate: true,
                duration: 0.5
            }
        );

    }

    // --------------------------------------------------------
    // Arrival detection
    // --------------------------------------------------------

    const directDistance =
        haversineDistance(
            lat,
            lon,
            selectedDestination.lat,
            selectedDestination.lon
        );

    if (
        directDistance <= 50
    ) {

        finishJourney();

        return;

    }

}
function finishJourney() {

    console.log(
        "Destination reached"
    );

    drivingMode = false;

    stopLiveLocationTracking();

    updateLiveRiskMarker(null);

    if (window.dom.startJourneyBtn) {

        window.dom.startJourneyBtn.textContent =
            "Journey Complete";

        window.dom.startJourneyBtn.disabled =
            false;

        window.dom.startJourneyBtn.classList.remove(
            "journey-active"
        );

    }

    if (window.dom.stopJourneyBtn) {

        window.dom.stopJourneyBtn.style.display =
            "none";

        window.dom.stopJourneyBtn.disabled =
            true;

    }

    if (window.dom.routesContainer) {

        window.dom.routesContainer.style.display =
            "block";

    }

    alert(
        "You have reached your destination."
    );

}
// ============================================================
// LIVE RISK
// ============================================================

async function updateLiveRisk(
    lat,
    lon
) {

    try {

        const response =
            await fetch(
                `${BACKEND_URL}/live-risk`,
                {

                    method: "POST",

                    headers: {

                        "Content-Type":
                            "application/json"

                    },

                    body: JSON.stringify({

                        latitude: lat,

                        longitude: lon

                    })

                }
            );


        if (!response.ok) {

            throw new Error(
                `Live risk request failed: ${response.status}`
            );

        }


        const data =
            await response.json();


        console.log(
            "LIVE RISK:",
            data
        );


        // ====================================================
        // IMPORTANT:
        //
        // Backend may return the nearest accident prediction
        // even when it is hundreds or thousands of metres away.
        //
        // Do NOT display that distant prediction as the
        // current road risk.
        // ====================================================

        const riskDistance =
            Number(
                data.distance_to_risk_location_m
            );


        if (
            data.risk_location &&
            Number.isFinite(
                riskDistance
            ) &&
            riskDistance <= 100
        ) {

            updateLiveRiskMarker(
                data.risk_location
            );

        } else {

            updateLiveRiskMarker(
                null
            );

        }


        // ====================================================
        // IMPORTANT:
        //
        // Prefer the actual current road risk.
        //
        // prediction_risk_score is only the nearest accident
        // prediction and should NOT override current road risk
        // when it is far away.
        // ====================================================

        const score =
            Number(
                data.risk_score ??
                data.road_risk_score ??
                data.accident_risk_score ??
                0
            );


        const safeScore =
            Number.isFinite(score)
                ? Math.max(
                    0,
                    Math.min(
                        100,
                        score
                    )
                )
                : 0;


        const level =
            data.risk_level ||
            getRiskLevel(
                safeScore
            );


        updateLiveRiskCard(
            safeScore,
            level,
            data.road_name
        );

        recordTripRisk(data);
        showRiskWarning(data);
        showHighRiskAheadWarning(data);

    } catch (error) {

        console.error(
            "Live risk update failed:",
            error
        );

    }

}

// ============================================================
// RISK WARNING
// ============================================================

function showRiskWarning(data) {

    if (!data) {
        return;
    }


    const riskDistance =
        Number(
            data.distance_to_risk_location_m
        );


    const riskLocation =
        data.risk_location;


    const currentRiskScore = Number(data.risk_score ?? 0);
const predictionRiskScore = Number(data.prediction_risk_score ?? 0);
const roadRiskScore = Number(data.road_risk_score ?? 0);

const riskScore =
    currentRiskScore > 0
        ? currentRiskScore
        : Math.max(
            predictionRiskScore,
            roadRiskScore
        );

    console.log("RISK WARNING CHECK:", {
    distance: riskDistance,
    riskScore: riskScore,
    riskLocation: riskLocation,
    predictionRisk: data.prediction_risk_score
});
    const riskLevel =
        String(
            data.risk_level ||
            getRiskLevel(riskScore)
        ).toUpperCase();


    // --------------------------------------------------------
    // Only warn when the user is actually close to the
    // predicted risk location.
    // --------------------------------------------------------

    if (
        !riskLocation ||
        !Number.isFinite(riskDistance) ||
        riskDistance > 100
    ) {

        return;

    }


    // Only medium/high risk
    if (riskScore < 30) {
        return;
    }


    const warningId =
        String(
            riskLocation.sl_no ??
            riskLocation.location_name ??
            "risk-area"
        );


    // Don't repeatedly show the same warning
    if (
        lastRiskWarningId === warningId &&
        riskWarningActive
    ) {

        return;

    }


    lastRiskWarningId =
        warningId;

    riskWarningActive =
        true;


    let title =
        "⚠️ Risky Area";


    let message =
        "Please stay alert and drive carefully.";


    if (
        riskScore >= 60 ||
        riskLevel === "HIGH"
    ) {

        title =
            "🚨 High-Risk Area";

        message =
            "You are entering a high-risk accident zone. Please slow down and stay alert.";

    } else {

        title =
            "⚠️ Caution Area";

        message =
            "Accident risk is elevated in this area. Please be careful.";

    }


    displayRiskWarningPopup(
        title,
        message,
        riskScore,
        riskLocation.location_name ||
        data.road_name ||
        "Current road"
    );

}

function displayRiskWarningPopup(
    title,
    message,
    score,
    locationName
) {

    let popup =
        document.getElementById(
            "riskWarningPopup"
        );


    if (!popup) {

        popup =
            document.createElement(
                "div"
            );

        popup.id =
            "riskWarningPopup";

        popup.className =
            "risk-warning-popup";

        document.body.appendChild(
            popup
        );

    }


    popup.innerHTML = `

        <div class="risk-warning-top">

            <strong>
                ${escapeHtml(title)}
            </strong>

            <button
                type="button"
                id="closeRiskWarningBtn">
                ×
            </button>

        </div>


        <div class="risk-warning-location">

            ${escapeHtml(locationName)}

        </div>


        <div class="risk-warning-score">

            Risk Score:
            <strong>
                ${Number(score).toFixed(0)}/100
            </strong>

        </div>


        <div class="risk-warning-message">

            ${escapeHtml(message)}

        </div>

    `;


    popup.classList.add(
        "show"
    );


    const closeButton =
        document.getElementById(
            "closeRiskWarningBtn"
        );


    if (closeButton) {

        closeButton.onclick =
            closeRiskWarning;

    }


    setTimeout(
        () => {

            closeRiskWarning();

        },
        8000
    );

}


function closeRiskWarning() {

    const popup =
        document.getElementById(
            "riskWarningPopup"
        );


    if (popup) {

        popup.classList.remove(
            "show"
        );

    }


    riskWarningActive =
        false;

}

function isRiskLocationNearSelectedRoute(
    riskLatitude,
    riskLongitude,
    maxDistanceMeters = 120
) {
    if (!selectedRoute) {
        return false;
    }

    const coordinates =
        selectedRoute.coordinates ||
        selectedRoute.route_coordinates ||
        [];

    if (!Array.isArray(coordinates) || coordinates.length === 0) {
        console.warn(
            "No selected route coordinates available for route-risk check."
        );

        return false;
    }

    const toRadians = value =>
        value * Math.PI / 180;

    const distanceMeters = (
        lat1,
        lon1,
        lat2,
        lon2
    ) => {

        const R = 6371000;

        const dLat =
            toRadians(lat2 - lat1);

        const dLon =
            toRadians(lon2 - lon1);

        const a =
            Math.sin(dLat / 2) ** 2 +
            Math.cos(toRadians(lat1)) *
            Math.cos(toRadians(lat2)) *
            Math.sin(dLon / 2) ** 2;

        const c =
            2 *
            Math.atan2(
                Math.sqrt(a),
                Math.sqrt(1 - a)
            );

        return R * c;
    };

    for (const point of coordinates) {

        let routeLat;
        let routeLon;

        if (Array.isArray(point)) {
            routeLat = Number(point[0]);
            routeLon = Number(point[1]);
        } else if (point && typeof point === "object") {
            routeLat = Number(
                point.lat ??
                point.latitude
            );

            routeLon = Number(
                point.lng ??
                point.lon ??
                point.longitude
            );
        }

        if (
            !Number.isFinite(routeLat) ||
            !Number.isFinite(routeLon)
        ) {
            continue;
        }

        const distance =
            distanceMeters(
                riskLatitude,
                riskLongitude,
                routeLat,
                routeLon
            );

        if (distance <= maxDistanceMeters) {
            return true;
        }
    }

    return false;
}
function showHighRiskAheadWarning(data) {

    if (!data || !drivingMode) {
        return;
    }

    const distance =
        Number(data.distance_to_risk_location_m);

    const riskScore =
        Number(data.prediction_risk_score ?? 0);

    const riskLocation =
        data.risk_location;

    // Only warn about a risk location that is actually ahead.
    if (
        !riskLocation ||
        !Number.isFinite(distance) ||
        distance <= 100 ||
        distance > 1000 ||
        riskScore < 60
    ) {
        return;
    }
    const riskIsOnSelectedRoute =
    isRiskLocationNearSelectedRoute(
        Number(riskLocation.latitude),
        Number(riskLocation.longitude),
        120
    );

console.log(
    "HIGH-RISK AHEAD ROUTE CHECK:",
    {
        riskLocation,
        distance,
        riskScore,
        riskIsOnSelectedRoute
    }
);

if (!riskIsOnSelectedRoute) {
    console.log(
        "High-risk location ignored because it is not on the selected route."
    );

    return;
}

    const warningId =
        String(
            riskLocation.sl_no ??
            riskLocation.location_name ??
            "high-risk-area"
        );

    // Prevent the same warning from appearing repeatedly.
    if (
        lastAheadWarningId === warningId &&
        aheadWarningActive
    ) {
        return;
    }

    lastAheadWarningId =
        warningId;

    aheadWarningActive =
        true;

    const distanceKm =
        distance / 1000;

    let distanceText;

    if (distanceKm < 1) {
        distanceText =
            `${Math.round(distance)} m ahead`;
    } else {
        distanceText =
            `${distanceKm.toFixed(1)} km ahead`;
    }

    displayHighRiskAheadPopup(
        distanceText,
        riskScore,
        riskLocation.location_name ||
        "High-risk accident area"
    );
}

function displayHighRiskAheadPopup(
    distanceText,
    score,
    locationName
) {

    let popup =
        document.getElementById(
            "highRiskAheadPopup"
        );

    if (!popup) {

        popup =
            document.createElement("div");

        popup.id =
            "highRiskAheadPopup";

        popup.className =
            "high-risk-ahead-popup";

        document.body.appendChild(
            popup
        );
    }

    popup.innerHTML = `
        <div class="high-risk-ahead-top">

            <div class="high-risk-ahead-icon">
                🚨
            </div>

            <div>
                <strong>
                    High-Risk Area Ahead
                </strong>

                <div class="high-risk-ahead-distance">
                    ${escapeHtml(distanceText)}
                </div>
            </div>

            <button
                type="button"
                id="closeHighRiskAheadBtn">
                ×
            </button>

        </div>

        <div class="high-risk-ahead-location">
            ${escapeHtml(locationName)}
        </div>

        <div class="high-risk-ahead-score">
            Risk score:
            <strong>
                ${Number(score).toFixed(0)}/100
            </strong>
        </div>

        <div class="high-risk-ahead-message">
            Slow down and stay alert. This area has
            elevated historical accident risk.
        </div>
    `;

    popup.classList.add("show");

    const closeButton =
        document.getElementById(
            "closeHighRiskAheadBtn"
        );

    if (closeButton) {
        closeButton.onclick =
            closeHighRiskAheadWarning;
    }

    setTimeout(() => {

        closeHighRiskAheadWarning();

    }, 10000);
}

function closeHighRiskAheadWarning() {

    const popup =
        document.getElementById(
            "highRiskAheadPopup"
        );

    if (popup) {
        popup.classList.remove("show");
    }

    aheadWarningActive =
        false;
}
// ============================================================
// LIVE RISK MARKER
// ============================================================

function updateLiveRiskMarker(
    riskLocation
) {

    if (!map) {
        return;
    }


    if (liveRiskMarker) {

        map.removeLayer(
            liveRiskMarker
        );

        liveRiskMarker =
            null;

    }


    if (liveRiskCircle) {

        map.removeLayer(
            liveRiskCircle
        );

        liveRiskCircle =
            null;

    }


    if (!riskLocation) {

        return;

    }


    const lat =
        Number(
            riskLocation.latitude ??
            riskLocation.lat
        );

    const lon =
        Number(
            riskLocation.longitude ??
            riskLocation.lon
        );

    const risk =
        Number(
            riskLocation.risk ??
            riskLocation.predicted_risk ??
            0
        );


    if (
        !Number.isFinite(lat) ||
        !Number.isFinite(lon)
    ) {

        return;

    }


    let color =
        "#22c55e";


    if (risk >= 60) {

        color =
            "#ef4444";

    } else if (risk >= 30) {

        color =
            "#f59e0b";

    }


    liveRiskMarker =
        L.circleMarker(
            [lat, lon],
            {

                radius: 9,

                color,

                fillColor: color,

                fillOpacity: 0.9,

                weight: 3

            }
        ).addTo(map);


    liveRiskMarker.bindPopup(`
        <strong>Nearby accident-risk location</strong><br>
        Risk: ${risk.toFixed(1)}<br>
        ${escapeHtml(
            riskLocation.location_name || ""
        )}
    `);


    liveRiskCircle =
        L.circle(
            [lat, lon],
            {

                radius: 100,

                color,

                fillColor: color,

                fillOpacity: 0.12,

                weight: 1

            }
        ).addTo(map);

}


// ============================================================
// LIVE RISK CARD
// ============================================================

function updateLiveRiskCard(
    score,
    level,
    roadName
) {

    if (window.dom.riskScore) {

        window.dom.riskScore.textContent =
            Number(score).toFixed(0);

    }


    if (window.dom.riskLevel) {

        window.dom.riskLevel.textContent =
            level;

    }


    if (window.dom.roadName) {

        window.dom.roadName.textContent =
            roadName ||
            "Current road";

    }


    if (window.dom.riskCard) {

        window.dom.riskCard.dataset.riskLevel =
            String(level).toLowerCase();

    }

}

// ============================================================
// BACKEND HEALTH CHECK
// ============================================================

async function checkBackend() {

    try {

        const response =
            await fetch(
                `${BACKEND_URL}/`
            );

        if (response.ok) {

            console.log(
                "Backend connected successfully."
            );

        } else {

            console.warn(
                "Backend responded with:",
                response.status
            );

        }

    } catch (error) {

        console.warn(
            "Backend is not reachable:",
            error
        );

    }

}


// ============================================================
// HELPERS
// ============================================================

function getRiskScore(
    route
) {

    if (!route) {
        return 0;
    }


    const value =
        route.risk_score ??
        route.average_risk ??
        route.max_risk ??
        0;


    const number =
        Number(value);


    return Number.isFinite(
        number
    )
        ? Math.max(
            0,
            Math.min(
                100,
                number
            )
        )
        : 0;

}


function getRiskLevel(
    score
) {

    const value =
        Number(score);


    if (value >= 60) {

        return "HIGH";

    }


    if (value >= 30) {

        return "MEDIUM";

    }


    return "LOW";

}


function riskClass(
    level
) {

    return String(
        level || "LOW"
    ).toLowerCase();

}


function formatDistance(
    km,
    meters
) {

    let value =
        Number(km);


    if (
        !Number.isFinite(value)
    ) {

        const m =
            Number(meters);


        if (
            Number.isFinite(m)
        ) {

            value =
                m / 1000;

        }

    }


    if (
        !Number.isFinite(value)
    ) {

        return "--";

    }


    if (value < 1) {

        return (
            Math.round(
                value * 1000
            ) +
            " m"
        );

    }


    return (
        value.toFixed(2) +
        " km"
    );

}


function formatBackendETA(
    minutes
) {

    const value =
        Number(minutes);


    if (
        !Number.isFinite(value)
    ) {

        return "--";

    }


    if (value < 1) {

        return "< 1 min";

    }


    if (value < 60) {

        return (
            Math.round(value) +
            " min"
        );

    }


    const hours =
        Math.floor(
            value / 60
        );


    const remaining =
        Math.round(
            value % 60
        );


    if (
        remaining === 0
    ) {

        return (
            hours +
            " hr"
        );

    }


    return (
        hours +
        " hr " +
        remaining +
        " min"
    );

}


function haversineDistance(
    lat1,
    lon1,
    lat2,
    lon2
) {

    const R =
        6371000;


    const p1 =
        lat1 *
        Math.PI /
        180;


    const p2 =
        lat2 *
        Math.PI /
        180;


    const dp =
        (lat2 - lat1) *
        Math.PI /
        180;


    const dl =
        (lon2 - lon1) *
        Math.PI /
        180;


    const a =
        Math.sin(dp / 2) *
        Math.sin(dp / 2) +
        Math.cos(p1) *
        Math.cos(p2) *
        Math.sin(dl / 2) *
        Math.sin(dl / 2);


    return (
        2 *
        R *
        Math.atan2(
            Math.sqrt(a),
            Math.sqrt(1 - a)
        )
    );

}


function escapeHtml(
    value
) {

    return String(
        value ?? ""
    )
    .replace(
        /&/g,
        "&amp;"
    )
    .replace(
        /</g,
        "&lt;"
    )
    .replace(
        />/g,
        "&gt;"
    )
    .replace(
        /"/g,
        "&quot;"
    )
    .replace(
        /'/g,
        "&#039;"
    );

}