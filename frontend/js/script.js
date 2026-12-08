console.log("ShoreCast JavaScript loaded successfully");

let allBeaches = [];
let selectedBeachId = null;
// SHORECAST AI - LOAD BEACHES

async function loadBeaches() {

    const container = document.getElementById("beachesContainer");

    try {

        const response = await fetch("http://127.0.0.1:8000/beaches");

        if (!response.ok) {
            throw new Error("Failed to fetch beaches");
        }

        const data = await response.json();
const beaches = data.beaches;
console.log("Loaded Beaches:", beaches.map(b => ({
    id: b.beach_id,
    name: b.name
})));
allBeaches = beaches;
populatePlacesBeachDropdown();
populateConditionsBeachDropdown();
        container.innerHTML = "";

        if (beaches.length === 0) {
            container.innerHTML = `
                <div class="col-12 text-center">
                    <p>No beaches available.</p>
                </div>
            `;
            return;
        }

        beaches.forEach(beach => {

            container.innerHTML += `
                <div class="col-md-6 col-lg-4">
                    <div class="beach-card">

<img
    src="${beach.image_url || 'https://images.unsplash.com/photo-1507525428034-b723cf961d3e?w=800'}"
    alt="${beach.name}"
    class="beach-image"
>

                       
<div class="beach-card-content">
    <span class="badge bg-info text-dark">
        Beach Destination
    </span>

    <h4>${beach.name}</h4>

    <p>
        📍 ${beach.city_or_town}, ${beach.state}
    </p>

    <p>
        ${beach.description || "Discover this beautiful coastal destination."}
    </p>
    
<button
    class="btn btn-primary w-100 mt-2"
    onclick="viewBeach(${beach.beach_id})">
    View Details
</button>

</div>


                    </div>
                </div>
            `;

        });

    } catch (error) {

        console.error("Beach loading error:", error);

        container.innerHTML = `
            <div class="col-12 text-center">
                <p>Unable to load beaches. Please check your backend.</p>
            </div>
        `;

    }
}

// Load beaches when page opens
document.addEventListener("DOMContentLoaded", loadBeaches);


// VIEW BEACH DETAILS


// VIEW BEACH DETAILS
function viewBeach(beachId) {
    selectedBeachId = beachId;

    document.getElementById("suitabilityResult").innerHTML = "";
console.log("Selected Beach ID:", selectedBeachId);

    const beach = allBeaches.find(
        item => item.beach_id === beachId
    );

    if (!beach) {
        alert("Beach information not found!");
        return;
    }

    document.getElementById("modalBeachName").textContent =
        beach.name;

    document.getElementById("modalBeachDetails").innerHTML = `
        <p><strong>Location:</strong>
            ${beach.city_or_town || "Not available"},
            ${beach.state || "Not available"}
        </p>

        <p><strong>District:</strong>
            ${beach.district || "Not available"}
        </p>

        <p><strong>Description:</strong>
            ${beach.description || "No description available."}
        </p>

        <p><strong>Latitude:</strong>
            ${beach.latitude ?? "Not available"}
        </p>

        <p><strong>Longitude:</strong>
            ${beach.longitude ?? "Not available"}
        </p>
    `;

    const modalElement =
        document.getElementById("beachDetailsModal");

    const modal =
        bootstrap.Modal.getOrCreateInstance(modalElement);

    modal.show();
}
document.getElementById("checkSuitabilityBtn").addEventListener("click", async function () {

    if (!selectedBeachId) {
        alert("Please select a beach first!");
        return;
    }

    const button = this;
    button.textContent = "Checking...";
    button.disabled = true;

    
    try {
        const beachId = selectedBeachId;

        const [weatherResponse, marineResponse] =
            await Promise.all([
                fetch(
                    `http://127.0.0.1:8000/weather?beach_id=${beachId}`
                ),
                fetch(
                    `http://127.0.0.1:8000/marine?beach_id=${beachId}`
                )
            ]);

        if (!weatherResponse.ok || !marineResponse.ok) {
            throw new Error("Unable to refresh beach data.");
        }

        const response = await fetch(
            `http://127.0.0.1:8000/beaches/${beachId}/suitability`,
            {
                method: "POST"
            }
        );

        if (selectedBeachId !== beachId) return;


        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to check suitability");
        }

       const resultContainer = document.getElementById("suitabilityResult");
resultContainer.innerHTML = `
    <div class="suitability-card">
        <div class="suitability-heading">
            🌊 Beach Suitability Assessment
        </div>

        <div class="suitability-score">
            <span>${data.score}</span>
            <small>/ 100</small>
        </div>

        <div class="suitability-category">
            ${data.category.toUpperCase()}
        </div>

        <div class="suitability-progress">
            <div class="suitability-progress-fill"
                 style="width: ${Math.max(0, Math.min(100, Number(data.score)))}%">
            </div>
        </div>

        <p class="suitability-explanation">
            ${data.explanation || "Preliminary assessment based on available weather and marine data."}
        </p>

        <p class="suitability-disclaimer">
            Assessment is informational only. Always follow official beach safety warnings.
        </p>
    </div>
`;
    } catch (error) {
        console.error("Suitability error:", error);
        alert("Error: " + error.message);

    } finally {
        button.textContent = "Check Suitability";
        button.disabled = false;
    }
});

document.getElementById("loadConditionsBtn").addEventListener("click", async function () {

    const button = this;
    const container = document.getElementById("conditionsContainer");
    const beachId = document.getElementById(
    "conditionsBeachSelect"
).value;

if (!beachId) {
    alert("Please select a beach first!");
    return;
}

    button.textContent = "Loading...";
    button.disabled = true;

    container.innerHTML = `
        <div class="col-12 text-center">
            <p>Fetching live beach conditions...</p>
        </div>
    `;

    try {
       const [weatherResponse, marineResponse] =
    await Promise.all([

        fetch(
            `http://127.0.0.1:8000/weather?beach_id=${beachId}`
        ),

        fetch(
            `http://127.0.0.1:8000/marine?beach_id=${beachId}`
        )
    ]);

if (!weatherResponse.ok || !marineResponse.ok) {
    throw new Error("Unable to fetch beach conditions.");
}

const marineLatestResponse = await fetch(
    `http://127.0.0.1:8000/marine/latest?beach_id=${beachId}`
);

if (!marineLatestResponse.ok) {
    throw new Error("Marine data is unavailable.");
}

        if (!weatherResponse.ok || !marineResponse.ok) {
            throw new Error("Unable to fetch beach conditions.");
        }

        const weather = await weatherResponse.json();
        const marine = await marineResponse.json();
        const marineLatest = await marineLatestResponse.json();

        console.log("Weather Data:", weather);
console.log("Marine Data:", marine);
console.log("Latest Marine Readings:", marineLatest);
      const updatedAt = new Date().toLocaleString("en-IN");

container.innerHTML = `
    <div class="col-12 text-center mb-3">
        <h4 class="fw-bold text-primary" id="liveBeachName"></h4>
        <p class="text-muted">🕒 Last updated: ${updatedAt}</p>
    </div>

    <div class="col-md-4">
        <div class="condition-card">
            <h5>🌡️ Temperature</h5>
            <div class="condition-value">${weather.temperature_c} °C</div>
            <p class="condition-label">Current temperature</p>
        </div>
    </div>

    <div class="col-md-4">
        <div class="condition-card">
            <h5>💧 Humidity</h5>
            <div class="condition-value">${weather.humidity_percent}%</div>
            <p class="condition-label">Air humidity</p>
        </div>
    </div>

    <div class="col-md-4">
        <div class="condition-card">
            <h5>🌧️ Rainfall</h5>
            <div class="condition-value">${weather.rainfall_mm} mm</div>
            <p class="condition-label">Rainfall measurement</p>
        </div>
    </div>

    <div class="col-md-4">
        <div class="condition-card">
            <h5>💨 Wind Speed</h5>
            <div class="condition-value">${weather.wind_speed_mps} m/s</div>
            <p class="condition-label">Current wind speed</p>
        </div>
    </div>

    <div class="col-md-4">
        <div class="condition-card">
            <h5>🌊 Wave Height</h5>
            <div class="condition-value">${marineLatest.wave_height_m ?? "N/A"} m</div>
            <p class="condition-label">Marine forecast</p>
        </div>
    </div>

    <div class="col-md-4">
        <div class="condition-card">
            <h5>🌐 Ocean Current</h5>
            <div class="condition-value">${marineLatest.current_speed_mps ?? "N/A"} m/s</div>
            <p class="condition-label">Current speed</p>
        </div>
    </div>

    <div class="col-md-4">
        <div class="condition-card">
            <h5>🌊 Wave Period</h5>
            <div class="condition-value">${marineLatest.wave_period_s ?? "N/A"} s</div>
            <p class="condition-label">Wave period</p>
        </div>
    </div>

    <div class="col-md-4">
        <div class="condition-card">
            <h5>☁️ Weather</h5>
            <div class="condition-value fs-5">${weather.weather}</div>
            <p class="condition-label">Current weather condition</p>
        </div>
    </div>

    <div class="col-12 text-center mt-3">
        <p class="text-muted small">
            Weather and marine forecasts are informational, not official beach-safety warnings.
        </p>
    </div>
`;
document.getElementById("liveBeachName").textContent =
    weather.beach_name;

    } catch (error) {
        console.error("Conditions error:", error);

        container.innerHTML = `
            <div class="col-12 text-center text-danger">
                Unable to load beach conditions.
                Please try again.
            </div>
        `;

    } finally {
        button.textContent = "Refresh Live Conditions";
        button.disabled = false;
    }
});

// DISCOVER NEARBY PLACES

let allPlaces = [];
let selectedPlaceType = "all";

function populatePlacesBeachDropdown() {
    const dropdown = document.getElementById("placesBeachSelect");

    if (!dropdown) return;

    dropdown.innerHTML = `
        <option value="">Select a beach</option>
    `;

    allBeaches.forEach(beach => {
        dropdown.innerHTML += `
            <option value="${beach.beach_id}">
                ${beach.name}
            </option>
        `;
    });
}


// Load places for selected beach

async function loadNearbyPlaces(beachId) {
    const container = document.getElementById("placesContainer");

    container.innerHTML = `
        <div class="col-12 text-center">
            <p>Loading nearby places...</p>
        </div>
    `;

    try {
        const response = await fetch(
            `http://127.0.0.1:8000/beaches/${beachId}/places`
        );

        if (!response.ok) {
            throw new Error("Unable to load nearby places.");
        }

        const data = await response.json();

        allPlaces = data.places || [];
        console.log("API response:", data);
console.log("Total places received:", allPlaces.length);
console.log("First place:", allPlaces[0]);

        displayNearbyPlaces();

    } catch (error) {
        console.error("Places loading error:", error);

        container.innerHTML = `
            <div class="col-12 text-center text-danger">
                Unable to load nearby places.
            </div>
        `;
    }
}


// Display places

function displayNearbyPlaces() {
    const container = document.getElementById("placesContainer");
    console.log("Places available for display:", allPlaces.length);
console.log("Selected category:", selectedPlaceType);

    const filteredPlaces = selectedPlaceType === "all"
        ? allPlaces
        : allPlaces.filter(place =>
            place.place_type?.toLowerCase() === selectedPlaceType
        );
        console.log("Filtered places count:", filteredPlaces.length);

    if (filteredPlaces.length === 0) {
        container.innerHTML = `
            <div class="col-12 text-center">
                <p>No places found in this category.</p>
            </div>
        `;
        return;
    }

    container.innerHTML = filteredPlaces.map(place => `
        <div class="col-md-4">
            <div class="place-card">
                <span class="place-type">
                    ${place.place_type || "Place"}
                </span>

                <h5 class="mt-2">${place.name || "Unnamed Place"}</h5>

                <p class="text-muted">
                    ${place.address || place.city || "Address unavailable"}
                </p>

                <p class="mb-1">
                    ⭐ ${place.rating ?? "Not rated"}
                </p>

                <p class="mb-1">
                    📍 ${place.distance_from_beach_km ?? "N/A"} km from beach
                </p>

                <p class="mb-0">
                    ${place.estimated_price != null
                        ? "Estimated price: ₹" + place.estimated_price
                        : ""}
                </p>
            </div>
        </div>
    `).join("");
    console.log("Generated place cards:", container.querySelectorAll(".place-card").length);
console.log("Places container:", container);
}


// Beach selection
document.addEventListener("DOMContentLoaded", function () {

    const placesDropdown = document.getElementById("placesBeachSelect");

    if (placesDropdown) {
        placesDropdown.addEventListener("change", function () {

            console.log("Selected beach ID:", this.value);

            if (this.value) {
                loadNearbyPlaces(this.value);
            } else {
                allPlaces = [];

                document.getElementById("placesContainer").innerHTML = `
                    <div class="col-12 text-center">
                        <p>Select a beach to discover nearby places.</p>
                    </div>
                `;
            }
        });
    }

    document.querySelectorAll(".place-filter").forEach(button => {
        button.addEventListener("click", function () {

            selectedPlaceType = this.dataset.type;

            document.querySelectorAll(".place-filter").forEach(btn => {
                btn.classList.remove("btn-primary", "active");
                btn.classList.add("btn-outline-primary");
            });

            this.classList.remove("btn-outline-primary");
            this.classList.add("btn-primary", "active");

            displayNearbyPlaces();
        });
    });

});

// ==============================
// COASTAL TRIP PLANNER FORM
// ==============================


const tripPlannerForm = document.getElementById("tripPlannerForm");

if (tripPlannerForm) {
    tripPlannerForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const startingLocation =
            document.getElementById("startingLocation").value.trim();

        const tripBudget =
            Number(document.getElementById("tripBudget").value);

        const tripDays =
            Number(document.getElementById("tripDays").value);

        const travellers =
            Number(document.getElementById("travellers").value);

        const resultBox =
            document.getElementById("tripPlannerResult");

        if (!startingLocation || tripBudget <= 0 ||
            tripDays <= 0 || travellers <= 0) {

            resultBox.innerHTML = `
                <div class="alert alert-danger">
                    Please enter valid trip details.
                </div>
            `;
            return;
        }

        resultBox.innerHTML = `
            <div class="alert alert-info">
                Generating your AI-powered coastal trip...
                Please wait.
            </div>
        `;

        try {
            const response = await fetch(
                "http://127.0.0.1:8000/trip-planner",
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        starting_location: startingLocation,
                        budget: tripBudget,
                        days: tripDays,
                        travellers: travellers
                    })
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Unable to generate trip plan."
                );
            }

            
            

            
const destination = data.destination || {};
const itinerary = data.itinerary || {};
const hotels = data.recommended_hotels || [];
const restaurants = data.recommended_restaurants || [];
const weather = destination.weather || {};
const marine = destination.marine_conditions || {};
const suitability = destination.suitability || {};
const budget = data.budget_analysis || {};
const tripPreferences = data.trip_preferences || {};

resultBox.innerHTML = `
    <div class="trip-result-card">

        <h3>🌊 Your AI Coastal Trip Plan</h3>

        <!-- DESTINATION -->
        <div class="trip-destination-banner">
            <div class="row align-items-center g-4">
                <div class="col-md-7">
                    <span class="badge bg-light text-dark mb-3">
                        Recommended Destination
                    </span>

                    <h4>${destination.name}</h4>

                    <p>📍 ${destination.city}, ${destination.state}</p>

                    <p>
                        Your coastal getaway is ready!
                        Explore the destination and enjoy your trip.
                    </p>
                </div>

                <div class="col-md-5">
                    <img
                        src="${destination.image_url || 'https://images.unsplash.com/photo-1507525428034-b723cf961d3e?w=800'}"
                        alt="${destination.name}"
                    >
                </div>
            </div>
        </div>

        <!-- TRIP OVERVIEW -->
        <div class="row g-3">

            <div class="col-6 col-md-3">
                <div class="trip-info-card">
                    <div class="info-label">Distance</div>
                    <div class="info-value">
                        ${Number(destination.distance_from_start_km).toFixed(0)}
                        km
                    </div>
                </div>
            </div>

            <div class="col-6 col-md-3">
                <div class="trip-info-card">
                    <div class="info-label">Suitability</div>
                    <div class="info-value trip-suitability-score">
    ${suitability.score ?? "N/A"}/100
</div>

<span class="badge ${
    suitability.score >= 70
        ? "bg-success"
        : suitability.score >= 40
            ? "bg-warning text-dark"
            : "bg-danger"
}">
    ${suitability.category || "Not assessed"}
</span>
                </div>
            </div>

            <div class="col-6 col-md-3">
                <div class="trip-info-card">
                    <div class="info-label">Trip Duration</div>
                    <div class="info-value">${tripPreferences.days ?? "N/A"} Days</div>
                </div>
            </div>

            <div class="col-6 col-md-3">
                <div class="trip-info-card">
                    <div class="info-label">Travellers</div>
                    <div class="info-value">${tripPreferences.travellers ?? "N/A"}</div>
                </div>
            </div>

        </div>

        ${suitability.explanation ? `
            <p class="mt-3 text-muted">
                <strong>Suitability details:</strong>
                ${suitability.explanation}
            </p>
        ` : ""}

        <div class="trip-result-section">
            <h4>🌤️ Live Weather Conditions</h4>

            <div class="row g-3">

                <div class="col-md-4">
                    <div class="trip-info-card">
                        <div class="info-label">Temperature</div>
                        <div class="info-value">
                            ${weather.temperature_c ?? "N/A"} °C
                        </div>
                    </div>
                </div>

                <div class="col-md-4">
                    <div class="trip-info-card">
                        <div class="info-label">Humidity</div>
                        <div class="info-value">
                            ${weather.humidity_percent ?? "N/A"}%
                        </div>
                    </div>
                </div>

                <div class="col-md-4">
                    <div class="trip-info-card">
                        <div class="info-label">Rainfall</div>
                        <div class="info-value">
                            ${weather.rainfall_mm ?? "N/A"} mm
                        </div>
                    </div>
                </div>

            </div>

            <p class="text-muted mt-2">
                Weather: ${weather.condition || "Unavailable"}
            </p>
        </div>

        <!-- MARINE CONDITIONS -->
        <div class="trip-result-section">
            <h4>🌊 Marine Conditions</h4>

            <div class="row g-3">

                <div class="col-md-4">
                    <div class="trip-info-card">
                        <div class="info-label">Wave Height</div>
                        <div class="info-value">
                            ${marine.wave_height_m ?? "N/A"} m
                        </div>
                    </div>
                </div>

                <div class="col-md-4">
                    <div class="trip-info-card">
                        <div class="info-label">Ocean Current</div>
                        <div class="info-value">
                            ${marine.current_speed_mps ?? "N/A"} m/s
                        </div>
                    </div>
                </div>

                <div class="col-md-4">
                    <div class="trip-info-card">
                        <div class="info-label">Sea Condition</div>
                        <div class="info-value fs-5">
                            ${marine.sea_condition || "Unavailable"}
                        </div>
                    </div>
                </div>

            </div>
        </div>

        <!-- BUDGET -->
        <div class="trip-result-section">
            <h4>💰 Budget Analysis</h4>

            <div class="trip-info-card">
                <p>
                    <strong>Your Budget:</strong>
                    ₹${Number(budget.user_budget ?? 0).toLocaleString("en-IN")}
                </p>

                <p>
                    <strong>Estimated Minimum:</strong>
                    ₹${Number(budget.estimated_minimum_budget ?? 0).toLocaleString("en-IN")}
                </p>

                <p>
    <strong>Budget Status:</strong>

    <span class="badge ${
        budget.status === "within_budget"
            ? "bg-success"
            : "bg-danger"
    }">
        ${
            budget.status === "within_budget"
                ? "✓ Within Budget"
                : "⚠ Budget Shortfall"
        }
    </span>
</p>

                <p class="mb-0">${budget.message || ""}</p>
            </div>
        </div>

        <!-- HOTELS -->
        <div class="trip-result-section">
            <h4>🏨 Recommended Hotels</h4>

            <div class="row g-3">
                ${
                    hotels.length
                    ? hotels.map(hotel => `
                        <div class="col-md-4">
                            <div class="trip-recommendation-card">
                                <h5>${hotel.name}</h5>
                                <p>⭐ ${hotel.rating ?? "Not rated"}</p>
                                <p>
                                    Estimated Price:
                                    ₹${hotel.estimated_price ?? "N/A"}
                                </p>
                                <small>
                                    ${hotel.distance_from_beach_km ?? "N/A"}
                                    km from beach
                                </small>
                            </div>
                        </div>
                    `).join("")
                    : `<div class="col-12">
                        <p>No hotel information available.</p>
                    </div>`
                }
            </div>
        </div>

        <!-- RESTAURANTS -->
        <div class="trip-result-section">
            <h4>🍽️ Recommended Restaurants</h4>

            <div class="row g-3">
                ${
                    restaurants.length
                    ? restaurants.map(restaurant => `
                        <div class="col-md-4">
                            <div class="trip-recommendation-card">
                                <h5>${restaurant.name}</h5>
                                <p>⭐ ${restaurant.rating ?? "Not rated"}</p>
                                <p>
                                    Estimated Price:
                                    ₹${restaurant.estimated_price ?? "N/A"}
                                </p>
                                <small>
                                    ${restaurant.distance_from_beach_km ?? "N/A"}
                                    km from beach
                                </small>
                            </div>
                        </div>
                    `).join("")
                    : `<div class="col-12">
                        <p>No restaurant information available.</p>
                    </div>`
                }
            </div>
        </div>

        <!-- ITINERARY -->
        <div class="trip-result-section">
            <h4>🗓️ AI-Generated Day-wise Itinerary</h4>

            ${
                (itinerary.daily_itinerary || []).map(day => `
                    <div class="day-itinerary mb-3">

                        <h5>Day ${day.day}</h5>

                        <p>
                            <strong>🌅 Morning:</strong>
                            ${day.morning?.activity || "No activity available."}

                            ${day.morning?.place_name
                                ? `<br><small>📍 ${day.morning.place_name}</small>`
                                : ""}
                        </p>

                        <p>
                            <strong>☀️ Afternoon:</strong>
                            ${day.afternoon?.activity || "No activity available."}

                            ${day.afternoon?.place_name
                                ? `<br><small>📍 ${day.afternoon.place_name}</small>`
                                : ""}
                        </p>

                        <p class="mb-0">
                            <strong>🌆 Evening:</strong>
                            ${day.evening?.activity || "No activity available."}

                            ${day.evening?.place_name
                                ? `<br><small>📍 ${day.evening.place_name}</small>`
                                : ""}
                        </p>

                    </div>
                `).join("")
                || "<p>No itinerary information available.</p>"
            }
        </div>

        <div class="alert alert-info mt-4 mb-0">
            <strong>Travel Safety Reminder:</strong>
            Always follow official weather and beach safety advisories
            before swimming or participating in water activities.
        </div>

    </div>
`;

        } catch (error) {
            console.error("Trip planner error:", error);

            resultBox.innerHTML = `
                <div class="alert alert-danger">
                    <h5>Trip Planning Failed</h5>
                    <p>${error.message}</p>
                    Please check whether the backend is running.
                </div>
            `;
        }
    });
}


function populateConditionsBeachDropdown() {

    const dropdown = document.getElementById(
        "conditionsBeachSelect"
    );

    if (!dropdown) {
        console.error("Beach dropdown not found");
        return;
    }

    dropdown.innerHTML =
        '<option value="">Select a beach</option>';

    allBeaches.forEach(beach => {

        const option = document.createElement("option");

        option.value = beach.beach_id;
        option.textContent = beach.name;

        dropdown.appendChild(option);
    });

    console.log(
        "Live conditions beaches loaded:",
        allBeaches.length
    );
}


async function loadLiveBeachDropdown() {

    const dropdown = document.getElementById(
        "conditionsBeachSelect"
    );

    if (!dropdown) {
        console.error("Dropdown not found");
        return;
    }

    try {
        const response = await fetch(
            "http://127.0.0.1:8000/beaches"
        );

        if (!response.ok) {
            throw new Error("Failed to load beaches");
        }

        const data = await response.json();

        dropdown.innerHTML =
            '<option value="">Select a beach</option>';

        data.beaches.forEach(beach => {

            const option = document.createElement("option");

            option.value = beach.beach_id;
            option.textContent = beach.name;

            dropdown.appendChild(option);
        });

        console.log("Beaches loaded:", data.beaches.length);

    } catch (error) {
        console.error("Dropdown error:", error);
    }
}

document.addEventListener(
    "DOMContentLoaded",
    loadLiveBeachDropdown
);
