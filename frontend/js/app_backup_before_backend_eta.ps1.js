// ============================================================
// SAFEROUTE AI - MAIN APPLICATION
// ============================================================

// ============================================================
// FIREBASE
// ============================================================

import { initializeApp } from
    "https://www.gstatic.com/firebasejs/12.19.0/firebase-app.js";

import {
    getAuth,
    GoogleAuthProvider,
    signInWithPopup,
    signOut,
    onAuthStateChanged
} from
    "https://www.gstatic.com/firebasejs/12.19.0/firebase-auth.js";

import { firebaseConfig } from "./firebase-config.js";


// ============================================================
// FIREBASE INITIALIZATION
// ============================================================

const firebaseApp =
    initializeApp(firebaseConfig);

const auth =
    getAuth(firebaseApp);

const googleProvider =
    new GoogleAuthProvider();


// ============================================================
// DOM ELEMENTS
// ============================================================

const splashScreen =
    document.getElementById("splashScreen");

const loginScreen =
    document.getElementById("loginScreen");

const appScreen =
    document.getElementById("appScreen");

const googleLoginButton =
    document.getElementById("googleLoginButton");

const loginStatus =
    document.getElementById("loginStatus");

const logoutButton =
    document.getElementById("logoutButton");

const directionsButton =
    document.getElementById("directionsButton");

const closeDirectionsButton =
    document.getElementById("closeDirectionsButton");

const directionsPanel =
    document.getElementById("directionsPanel");

const currentLocationButton =
    document.getElementById("currentLocationButton");

const useCurrentStartButton =
    document.getElementById("useCurrentStartButton");

const startLocationInput =
    document.getElementById("startLocationInput");

const destinationInput =
    document.getElementById("destinationInput");

const getRoutesButton =
    document.getElementById("getRoutesButton");

const routeStatus =
    document.getElementById("routeStatus");

const locationStatus =
    document.getElementById("locationStatus");

const routeResults =
    document.getElementById("routeResults");

const shortestDistance =
    document.getElementById("shortestDistance");

const shortestEta =
    document.getElementById("shortestEta");

const shortestRisk =
    document.getElementById("shortestRisk");

const safestDistance =
    document.getElementById("safestDistance");

const safestEta =
    document.getElementById("safestEta");

const safestRisk =
    document.getElementById("safestRisk");

const recommendationBox =
    document.getElementById("recommendationBox");

const zoomInButton =
    document.getElementById("zoomInButton");

const zoomOutButton =
    document.getElementById("zoomOutButton");

const liveRiskPanel =
    document.getElementById("liveRiskPanel");

const liveRiskScore =
    document.getElementById("liveRiskScore");

const liveRiskLevel =
    document.getElementById("liveRiskLevel");

const liveRoadName =
    document.getElementById("liveRoadName");


// ============================================================
// GLOBAL VARIABLES
// ============================================================

let map = null;

let currentLocationMarker = null;

let destinationMarker = null;

let startMarker = null;

let shortestRouteLayer = null;

let safestRouteLayer = null;

let shortestArrowLayer = null;

let safestArrowLayer = null;

let gpsWatchId = null;

let currentPosition = null;


// IMPORTANT:
// These store the actual coordinates selected
// from the search suggestions.

let selectedStartLocation = null;

let selectedDestination = null;


// Backend

const API_BASE =
    "http://127.0.0.1:8000";


// ============================================================
// SEARCH STATE
// ============================================================

let startSearchTimer = null;

let destinationSearchTimer = null;

let startSearchResults = [];

let destinationSearchResults = [];


// ============================================================
// SPLASH + AUTHENTICATION
// ============================================================

setTimeout(() => {

    splashScreen.classList.add("hidden");

    checkAuthentication();

}, 1200);


// ============================================================
// AUTHENTICATION
// ============================================================

function checkAuthentication() {

    onAuthStateChanged(
        auth,
        (user) => {

            if (user) {

                loginScreen.classList.add(
                    "hidden"
                );

                appScreen.classList.remove(
                    "hidden"
                );

                initializeMap();

                startLiveLocation();

            } else {

                appScreen.classList.add(
                    "hidden"
                );

                loginScreen.classList.remove(
                    "hidden"
                );

            }

        }
    );

}


// ============================================================
// GOOGLE LOGIN
// ============================================================

googleLoginButton.addEventListener(
    "click",
    async () => {

        loginStatus.textContent =
            "Opening Google sign-in...";

        googleLoginButton.disabled = true;

        try {

            await signInWithPopup(
                auth,
                googleProvider
            );

            loginStatus.textContent = "";

        } catch (error) {

            console.error(error);

            loginStatus.textContent =
                "Google sign-in failed: " +
                error.message;

            googleLoginButton.disabled =
                false;

        }

    }
);


// ============================================================
// LOGOUT
// ============================================================

logoutButton.addEventListener(
    "click",
    async () => {

        try {

            stopLiveLocation();

            await signOut(auth);

        } catch (error) {

            console.error(error);

        }

    }
);


// ============================================================
// MAP INITIALIZATION
// ============================================================

function initializeMap() {

    if (map !== null) {
        return;
    }


    map =
        L.map(
            "map",
            {
                zoomControl: false
            }
        ).setView(
            [17.3850, 78.4867],
            13
        );


    L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            maxZoom: 19,
            attribution:
                "&copy; OpenStreetMap contributors"
        }
    ).addTo(map);


    zoomInButton.addEventListener(
        "click",
        () => map.zoomIn()
    );


    zoomOutButton.addEventListener(
        "click",
        () => map.zoomOut()
    );

}


// ============================================================
// DIRECTIONS PANEL
// ============================================================

directionsButton.addEventListener(
    "click",
    () => {

        directionsPanel.classList.remove(
            "hidden"
        );

    }
);


closeDirectionsButton.addEventListener(
    "click",
    () => {

        directionsPanel.classList.add(
            "hidden"
        );

    }
);


// ============================================================
// CURRENT LOCATION
// ============================================================

currentLocationButton.addEventListener(
    "click",
    () => {

        requestCurrentLocation(true);

    }
);


useCurrentStartButton.addEventListener(
    "click",
    () => {

        requestCurrentLocation(true);

    }
);


// ============================================================
// REQUEST CURRENT LOCATION
// ============================================================

function requestCurrentLocation(
    centerMap
) {

    if (!navigator.geolocation) {

        locationStatus.textContent =
            "Geolocation is not supported.";

        return;

    }


    locationStatus.textContent =
        "Requesting your current location...";


    navigator.geolocation.getCurrentPosition(

        async (position) => {

            const lat =
                position.coords.latitude;

            const lon =
                position.coords.longitude;


            currentPosition = {
                lat,
                lon
            };


            // Current location should become
            // the selected starting location.

            selectedStartLocation = {
                lat,
                lon,
                displayName:
                    "Your current location"
            };


            showCurrentLocation(
                lat,
                lon,
                centerMap
            );


            startLocationInput.value =
                "Your location";


            try {

                const address =
                    await reverseGeocode(
                        lat,
                        lon
                    );

                startLocationInput.value =
                    address;

                selectedStartLocation = {
                    lat,
                    lon,
                    displayName: address
                };

            } catch {

                startLocationInput.value =
                    "Your location";

            }


            locationStatus.textContent =
                "Current location detected.";

        },

        (error) => {

            console.error(error);

            locationStatus.textContent =
                getLocationErrorMessage(
                    error
                );

        },

        {
            enableHighAccuracy: true,
            timeout: 15000,
            maximumAge: 5000
        }

    );

}


// ============================================================
// LOCATION ERROR
// ============================================================

function getLocationErrorMessage(
    error
) {

    if (error.code === 1) {
        return "Location permission was denied.";
    }

    if (error.code === 2) {
        return "Your location could not be determined.";
    }

    if (error.code === 3) {
        return "Location request timed out.";
    }

    return "Unable to get your location.";

}


// ============================================================
// SHOW CURRENT LOCATION
// ============================================================

function showCurrentLocation(
    lat,
    lon,
    centerMap = true
) {

    if (currentLocationMarker) {

        currentLocationMarker.setLatLng(
            [lat, lon]
        );

    } else {

        currentLocationMarker =
            L.marker(
                [lat, lon],
                {
                    title:
                        "Your current location"
                }
            ).addTo(map);

        currentLocationMarker.bindPopup(
            "You are here"
        );

    }


    if (centerMap) {

        map.setView(
            [lat, lon],
            16
        );

    }

}


// ============================================================
// LIVE GPS TRACKING
// ============================================================

function startLiveLocation() {

    if (!navigator.geolocation) {
        return;
    }


    if (gpsWatchId !== null) {
        return;
    }


    gpsWatchId =
        navigator.geolocation.watchPosition(

            async (position) => {

                const lat =
                    position.coords.latitude;

                const lon =
                    position.coords.longitude;


                currentPosition = {
                    lat,
                    lon
                };


                showCurrentLocation(
                    lat,
                    lon,
                    false
                );


                await updateLiveRisk(
                    lat,
                    lon
                );

            },

            (error) => {

                console.log(
                    "Live GPS:",
                    error.message
                );

            },

            {
                enableHighAccuracy: true,
                maximumAge: 3000,
                timeout: 10000
            }

        );


    liveRiskPanel.classList.remove(
        "hidden"
    );

}


function stopLiveLocation() {

    if (gpsWatchId !== null) {

        navigator.geolocation.clearWatch(
            gpsWatchId
        );

        gpsWatchId = null;

    }

}


// ============================================================
// LIVE ROAD RISK
// ============================================================

async function updateLiveRisk(
    lat,
    lon
) {

    try {

        const response =
            await fetch(
                `${API_BASE}/live-risk`,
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
            return;
        }


        const data =
            await response.json();


        liveRiskScore.textContent =
            Number(
                data.risk_score
            ).toFixed(0);


        liveRiskLevel.textContent =
            data.risk_level;


        liveRoadName.textContent =
            data.road_name ||
            "Current road";


        if (
            data.risk_level === "HIGH"
        ) {

            liveRiskLevel.style.color =
                "#d32f2f";

        } else if (
            data.risk_level === "MEDIUM"
        ) {

            liveRiskLevel.style.color =
                "#f57c00";

        } else {

            liveRiskLevel.style.color =
                "#2e7d32";

        }

    } catch (error) {

        console.log(
            "Live risk unavailable:",
            error.message
        );

    }

}


// ============================================================
// DESTINATION / START SEARCH
// ============================================================

createSearchContainers();


// START SEARCH

startLocationInput.addEventListener(
    "input",
    () => {

        selectedStartLocation = null;

        clearTimeout(
            startSearchTimer
        );


        const query =
            startLocationInput.value.trim();


        if (query.length < 2) {

            hideSuggestions(
                "startSuggestions"
            );

            return;

        }


        startSearchTimer =
            setTimeout(
                () => {

                    searchLocations(
                        query,
                        "start"
                    );

                },
                500
            );

    }
);


// DESTINATION SEARCH

destinationInput.addEventListener(
    "input",
    () => {

        selectedDestination = null;

        clearTimeout(
            destinationSearchTimer
        );


        const query =
            destinationInput.value.trim();


        if (query.length < 2) {

            hideSuggestions(
                "destinationSuggestions"
            );

            return;

        }


        destinationSearchTimer =
            setTimeout(
                () => {

                    searchLocations(
                        query,
                        "destination"
                    );

                },
                500
            );

    }
);


// ============================================================
// ENTER KEY
// ============================================================

startLocationInput.addEventListener(
    "keydown",
    (event) => {

        if (event.key === "Enter") {

            event.preventDefault();

            if (
                startSearchResults.length > 0
            ) {

                selectSearchResult(
                    startSearchResults[0],
                    "start"
                );

            }

        }

    }
);


destinationInput.addEventListener(
    "keydown",
    (event) => {

        if (event.key === "Enter") {

            event.preventDefault();

            if (
                destinationSearchResults.length > 0
            ) {

                selectSearchResult(
                    destinationSearchResults[0],
                    "destination"
                );

            } else {

                generateRoutes();

            }

        }

    }
);


// ============================================================
// CREATE SEARCH SUGGESTION BOXES
// ============================================================

function createSearchContainers() {

    createSuggestionBox(
        startLocationInput,
        "startSuggestions"
    );

    createSuggestionBox(
        destinationInput,
        "destinationSuggestions"
    );

}


function createSuggestionBox(
    input,
    id
) {

    if (
        document.getElementById(id)
    ) {
        return;
    }


    const box =
        document.createElement(
            "div"
        );


    box.id = id;


    box.style.position =
        "absolute";

    box.style.left =
        "0";

    box.style.right =
        "0";

    box.style.top =
        "100%";

    box.style.background =
        "#ffffff";

    box.style.borderRadius =
        "0 0 12px 12px";

    box.style.boxShadow =
        "0 4px 15px rgba(0,0,0,0.18)";

    box.style.zIndex =
        "9999";

    box.style.maxHeight =
        "260px";

    box.style.overflowY =
        "auto";

    box.style.display =
        "none";


    const parent =
        input.parentElement;


    if (
        getComputedStyle(
            parent
        ).position === "static"
    ) {

        parent.style.position =
            "relative";

    }


    parent.appendChild(box);

}


// ============================================================
// SEARCH LOCATIONS
// ============================================================

async function searchLocations(
    query,
    type
) {

    try {

        const url =
            "https://nominatim.openstreetmap.org/search" +
            `?format=json` +
            `&addressdetails=1` +
            `&limit=5` +
            `&countrycodes=in` +
            `&q=${encodeURIComponent(query)}`;


        const response =
            await fetch(
                url,
                {
                    headers: {
                        "Accept":
                            "application/json"
                    }
                }
            );


        if (!response.ok) {

            throw new Error(
                "Search service unavailable."
            );

        }


        const results =
            await response.json();


        if (type === "start") {

            startSearchResults =
                results;

            renderSuggestions(
                results,
                "start"
            );

        } else {

            destinationSearchResults =
                results;

            renderSuggestions(
                results,
                "destination"
            );

        }

    } catch (error) {

        console.error(
            "Search error:",
            error
        );

        hideSuggestions(
            type === "start"
                ? "startSuggestions"
                : "destinationSuggestions"
        );

    }

}


// ============================================================
// RENDER SEARCH SUGGESTIONS
// ============================================================

function renderSuggestions(
    results,
    type
) {

    const box =
        document.getElementById(
            type === "start"
                ? "startSuggestions"
                : "destinationSuggestions"
        );


    if (!box) {
        return;
    }


    box.innerHTML = "";


    if (!results.length) {

        const empty =
            document.createElement(
                "div"
            );

        empty.textContent =
            "No places found";

        empty.style.padding =
            "14px";

        empty.style.color =
            "#777";

        box.appendChild(
            empty
        );

        box.style.display =
            "block";

        return;

    }


    results.forEach(
        (result) => {

            const item =
                document.createElement(
                    "div"
                );


            item.style.padding =
                "12px 14px";

            item.style.cursor =
                "pointer";

            item.style.borderBottom =
                "1px solid #eeeeee";


            const title =
                document.createElement(
                    "div"
                );

            title.textContent =
                getResultTitle(
                    result
                );

            title.style.fontWeight =
                "600";


            const subtitle =
                document.createElement(
                    "div"
                );

            subtitle.textContent =
                result.display_name;

            subtitle.style.fontSize =
                "12px";

            subtitle.style.color =
                "#777";

            subtitle.style.marginTop =
                "3px";


            item.appendChild(
                title
            );

            item.appendChild(
                subtitle
            );


            item.addEventListener(
                "mouseenter",
                () => {

                    item.style.background =
                        "#f3f7ff";

                }
            );


            item.addEventListener(
                "mouseleave",
                () => {

                    item.style.background =
                        "#ffffff";

                }
            );


            item.addEventListener(
                "click",
                () => {

                    selectSearchResult(
                        result,
                        type
                    );

                }
            );


            box.appendChild(
                item
            );

        }
    );


    box.style.display =
        "block";

}


// ============================================================
// RESULT TITLE
// ============================================================

function getResultTitle(
    result
) {

    const address =
        result.address || {};


    return (
        address.road ||
        address.building ||
        address.amenity ||
        address.shop ||
        address.town ||
        address.city ||
        result.name ||
        "Selected location"
    );

}


// ============================================================
// SELECT SEARCH RESULT
// ============================================================

function selectSearchResult(
    result,
    type
) {

    const location = {

        lat:
            parseFloat(
                result.lat
            ),

        lon:
            parseFloat(
                result.lon
            ),

        displayName:
            result.display_name

    };


    if (type === "start") {

        selectedStartLocation =
            location;

        startLocationInput.value =
            getResultTitle(result);

        hideSuggestions(
            "startSuggestions"
        );


        if (map) {

            showStartMarker(
                location.lat,
                location.lon
            );

            map.setView(
                [
                    location.lat,
                    location.lon
                ],
                15
            );

        }

    } else {

        selectedDestination =
            location;

        destinationInput.value =
            getResultTitle(result);

        hideSuggestions(
            "destinationSuggestions"
        );


        if (map) {

            showDestinationMarker(
                location.lat,
                location.lon
            );

            map.setView(
                [
                    location.lat,
                    location.lon
                ],
                15
            );

        }

    }

}


// ============================================================
// HIDE SUGGESTIONS
// ============================================================

function hideSuggestions(
    id
) {

    const box =
        document.getElementById(id);


    if (box) {

        box.style.display =
            "none";

    }

}


// ============================================================
// DESTINATION / START MARKERS
// ============================================================

function showStartMarker(
    lat,
    lon
) {

    if (startMarker) {

        startMarker.remove();

    }


    startMarker =
        L.marker(
            [lat, lon],
            {
                title:
                    "Starting location"
            }
        ).addTo(map);


    startMarker.bindPopup(
        "Starting location"
    );

}


function showDestinationMarker(
    lat,
    lon
) {

    if (destinationMarker) {

        destinationMarker.remove();

    }


    destinationMarker =
        L.marker(
            [lat, lon],
            {
                title:
                    "Destination"
            }
        ).addTo(map);


    destinationMarker.bindPopup(
        "Destination"
    );

}


// ============================================================
// GET ROUTES
// ============================================================

getRoutesButton.addEventListener(
    "click",
    async () => {

        await generateRoutes();

    }
);


// ============================================================
// GENERATE ROUTES
// ============================================================

async function generateRoutes() {

    routeStatus.textContent =
        "Finding your route...";


    routeResults.classList.add(
        "hidden"
    );


    clearRoutes();


    try {

        // ----------------------------------------------------
        // START LOCATION
        // ----------------------------------------------------

        let start;


        // IMPORTANT:
        // If user explicitly searched for a start,
        // use that instead of GPS.

        if (selectedStartLocation) {

            start =
                selectedStartLocation;

        } else if (currentPosition) {

            start =
                currentPosition;

        } else {

            const startText =
                startLocationInput.value.trim();


            if (!startText) {

                throw new Error(
                    "Please select a starting location."
                );

            }


            start =
                await geocode(
                    startText
                );

        }


        // ----------------------------------------------------
        // DESTINATION
        // ----------------------------------------------------

        let destination;


        if (selectedDestination) {

            destination =
                selectedDestination;

        } else {

            const destinationText =
                destinationInput.value.trim();


            if (!destinationText) {

                throw new Error(
                    "Please select a destination."
                );

            }


            destination =
                await geocode(
                    destinationText
                );

        }


        // ----------------------------------------------------
        // HYDERABAD CHECK
        // ----------------------------------------------------

        if (
            !isInsideHyderabad(
                start.lat,
                start.lon
            ) ||
            !isInsideHyderabad(
                destination.lat,
                destination.lon
            )
        ) {

            throw new Error(
                "The current road-risk network covers Hyderabad. Please select locations inside Hyderabad."
            );

        }


        // ----------------------------------------------------
        // MARKERS
        // ----------------------------------------------------

        showStartMarker(
            start.lat,
            start.lon
        );


        showDestinationMarker(
            destination.lat,
            destination.lon
        );


        // ----------------------------------------------------
        // MAP
        // ----------------------------------------------------

        map.invalidateSize();


        // ----------------------------------------------------
        // BACKEND
        // ----------------------------------------------------

        routeStatus.textContent =
            "AI is calculating routes...";


        // Check backend first.

        const healthResponse =
            await fetch(
                `${API_BASE}/health`
            );


        if (!healthResponse.ok) {

            throw new Error(
                "SafeRoute backend is not available. Please start FastAPI on port 8000."
            );

        }


        const response =
            await fetch(
                `${API_BASE}/route`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body: JSON.stringify({

                        source_lat:
                            Number(
                                start.lat
                            ),

                        source_lon:
                            Number(
                                start.lon
                            ),

                        destination_lat:
                            Number(
                                destination.lat
                            ),

                        destination_lon:
                            Number(
                                destination.lon
                            )

                    })

                }
            );


        if (!response.ok) {

            const errorData =
                await response
                    .json()
                    .catch(
                        () => ({})
                    );


            throw new Error(
                errorData.detail ||
                "Route calculation failed."
            );

        }


        const data =
            await response.json();


        // ----------------------------------------------------
        // DRAW BOTH ROUTES
        // ----------------------------------------------------

        drawRoutes(
            data.shortest_route.coordinates,
            data.safest_route.coordinates
        );


        // ----------------------------------------------------
        // UPDATE ROUTE CARDS
        // ----------------------------------------------------

        updateRouteCards(
            data
        );


        routeResults.classList.remove(
            "hidden"
        );


        routeStatus.textContent =
            "Both routes calculated successfully.";


    } catch (error) {

        console.error(
            "Route error:",
            error
        );


        routeStatus.textContent =
            error.message;

    }

}


// ============================================================
// GEOCODING FALLBACK
// ============================================================

async function geocode(
    query
) {

    const url =
        "https://nominatim.openstreetmap.org/search" +
        `?format=json` +
        `&addressdetails=1` +
        `&limit=1` +
        `&countrycodes=in` +
        `&q=${encodeURIComponent(query)}`;


    const response =
        await fetch(
            url
        );


    if (!response.ok) {

        throw new Error(
            "Location search failed."
        );

    }


    const results =
        await response.json();


    if (!results.length) {

        throw new Error(
            `Could not find "${query}". Try selecting a suggestion.`
        );

    }


    return {

        lat:
            parseFloat(
                results[0].lat
            ),

        lon:
            parseFloat(
                results[0].lon
            ),

        displayName:
            results[0].display_name

    };

}


// ============================================================
// REVERSE GEOCODING
// ============================================================

async function reverseGeocode(
    lat,
    lon
) {

    const url =
        "https://nominatim.openstreetmap.org/reverse" +
        `?format=json` +
        `&lat=${lat}` +
        `&lon=${lon}`;


    const response =
        await fetch(
            url
        );


    if (!response.ok) {

        throw new Error(
            "Reverse geocoding failed."
        );

    }


    const data =
        await response.json();


    return (
        data.display_name ||
        `${lat.toFixed(5)}, ${lon.toFixed(5)}`
    );

}


// ============================================================
// HYDERABAD CHECK
// ============================================================

function isInsideHyderabad(
    lat,
    lon
) {

    return (
        lat >= 17.20 &&
        lat <= 17.60 &&
        lon >= 78.20 &&
        lon <= 78.70
    );

}


// ============================================================
// DRAW BOTH ROUTES
// ============================================================

function drawRoutes(
    shortestCoordinates,
    safestCoordinates
) {

    clearRoutes();


    const shortestLatLngs =
        normalizeCoordinates(
            shortestCoordinates
        );


    const safestLatLngs =
        normalizeCoordinates(
            safestCoordinates
        );


    // --------------------------------------------------------
    // Check whether routes are identical
    // --------------------------------------------------------

    const routesAreSame =
        areRoutesNearlySame(
            shortestLatLngs,
            safestLatLngs
        );


    // --------------------------------------------------------
    // BLUE SHORTEST ROUTE
    // --------------------------------------------------------

    shortestRouteLayer =
        L.polyline(
            shortestLatLngs,
            {
                color: "#1976d2",
                weight: 7,
                opacity: 0.95,
                lineCap: "round",
                lineJoin: "round"
            }
        ).addTo(map);


    // --------------------------------------------------------
    // GREEN SAFER ROUTE
    // --------------------------------------------------------

    safestRouteLayer =
        L.polyline(
            safestLatLngs,
            {
                color: "#2e7d32",
                weight:
                    routesAreSame
                        ? 4
                        : 7,
                opacity: 0.95,
                dashArray:
                    routesAreSame
                        ? "10 8"
                        : null,
                lineCap: "round",
                lineJoin: "round"
            }
        ).addTo(map);


    // --------------------------------------------------------
    // BLUE ARROWS
    // --------------------------------------------------------

    shortestArrowLayer =
        L.polylineDecorator(
            shortestRouteLayer,
            {

                patterns: [

                    {
                        offset: "8%",
                        repeat: "18%",

                        symbol:
                            L.Symbol.arrowHead({

                                pixelSize: 13,

                                polygon: false,

                                pathOptions: {

                                    stroke: true,

                                    weight: 3,

                                    color:
                                        "#1976d2"

                                }

                            })

                    }

                ]

            }
        ).addTo(map);


    // --------------------------------------------------------
    // GREEN ARROWS
    // --------------------------------------------------------

    safestArrowLayer =
        L.polylineDecorator(
            safestRouteLayer,
            {

                patterns: [

                    {
                        offset: "8%",
                        repeat: "18%",

                        symbol:
                            L.Symbol.arrowHead({

                                pixelSize: 13,

                                polygon: false,

                                pathOptions: {

                                    stroke: true,

                                    weight: 3,

                                    color:
                                        "#2e7d32"

                                }

                            })

                    }

                ]

            }
        ).addTo(map);


    // --------------------------------------------------------
    // FIT MAP TO BOTH ROUTES
    // --------------------------------------------------------

    const group =
        L.featureGroup([
            shortestRouteLayer,
            safestRouteLayer,
            startMarker,
            destinationMarker
        ].filter(Boolean));


    if (
        group.getBounds().isValid()
    ) {

        map.fitBounds(
            group.getBounds(),
            {
                padding: [
                    80,
                    80
                ]
            }
        );

    }


    // --------------------------------------------------------
    // ROUTE STATUS
    // --------------------------------------------------------

    if (routesAreSame) {

        routeStatus.textContent =
            "The shortest and safer routes are currently the same road path.";

    } else {

        routeStatus.textContent =
            "Blue = shortest route • Green = safer route";

    }

}


// ============================================================
// CHECK IF ROUTES ARE NEARLY IDENTICAL
// ============================================================

function areRoutesNearlySame(
    routeA,
    routeB
) {

    if (
        !routeA.length ||
        !routeB.length
    ) {

        return false;

    }


    if (
        Math.abs(
            routeA.length -
            routeB.length
        ) > 5
    ) {

        return false;

    }


    const sampleCount =
        Math.min(
            10,
            routeA.length,
            routeB.length
        );


    let differences = 0;


    for (
        let i = 0;
        i < sampleCount;
        i++
    ) {

        const a =
            routeA[
                Math.floor(
                    i *
                    routeA.length /
                    sampleCount
                )
            ];


        const b =
            routeB[
                Math.floor(
                    i *
                    routeB.length /
                    sampleCount
                )
            ];


        const distance =
            map.distance(
                a,
                b
            );


        differences +=
            distance;

    }


    return (
        differences /
        sampleCount
        <
        20
    );

}


// ============================================================
// NORMALIZE COORDINATES
// ============================================================

function normalizeCoordinates(
    coordinates
) {

    return coordinates.map(
        point => {

            if (
                Array.isArray(point)
            ) {

                return [
                    Number(point[0]),
                    Number(point[1])
                ];

            }


            return [
                Number(point.lat),
                Number(point.lon)
            ];

        }
    );

}


// ============================================================
// UPDATE ROUTE CARDS
// ============================================================

function updateRouteCards(
    data
) {

    const shortest =
        data.shortest_route;


    const safest =
        data.safest_route;


    const shortestDistanceKm =
        Number(
            shortest.distance_km
        );


    const safestDistanceKm =
        Number(
            safest.distance_km
        );


    const shortestRiskValue =
        Number(
            shortest.average_risk
        );


    const safestRiskValue =
        Number(
            safest.average_risk
        );


    shortestDistance.textContent =
        `${shortestDistanceKm.toFixed(2)} km`;


    safestDistance.textContent =
        `${safestDistanceKm.toFixed(2)} km`;


    shortestEta.textContent =
        estimateETA(
            shortestDistanceKm
        );


    safestEta.textContent =
        estimateETA(
            safestDistanceKm
        );


    shortestRisk.textContent =
        `${shortestRiskValue.toFixed(0)}/100`;


    safestRisk.textContent =
        `${safestRiskValue.toFixed(0)}/100`;


    recommendationBox.textContent =
        data.recommendation ||
        "Routes calculated using road-risk information.";

}


// ============================================================
// ETA
// ============================================================

function estimateETA(
    distanceKm
) {

    // Current project estimate.
    // Later we can replace this with
    // real traffic-based ETA.

    const averageSpeed =
        35;


    const minutes =
        Math.max(
            1,
            Math.round(
                (
                    distanceKm /
                    averageSpeed
                ) * 60
            )
        );


    if (minutes < 60) {

        return `${minutes} min`;

    }


    const hours =
        Math.floor(
            minutes / 60
        );


    const remaining =
        minutes % 60;


    return (
        `${hours} hr ` +
        `${remaining} min`
    );

}


// ============================================================
// CLEAR ROUTES
// ============================================================

function clearRoutes() {

    if (shortestRouteLayer) {

        shortestRouteLayer.remove();

        shortestRouteLayer = null;

    }


    if (safestRouteLayer) {

        safestRouteLayer.remove();

        safestRouteLayer = null;

    }


    if (shortestArrowLayer) {

        shortestArrowLayer.remove();

        shortestArrowLayer = null;

    }


    if (safestArrowLayer) {

        safestArrowLayer.remove();

        safestArrowLayer = null;

    }

}