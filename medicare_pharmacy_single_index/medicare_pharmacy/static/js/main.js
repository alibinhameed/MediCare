document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.querySelector(".menu-toggle");
  const nav = document.querySelector(".nav-links");
  if (toggle && nav) toggle.addEventListener("click", () => nav.classList.toggle("open"));

  document.querySelectorAll("form").forEach(form => {
    form.addEventListener("submit", event => {
      if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });
});
let map;
let marker;

function initMap() {
    const defaultLocation = [17.2992, 78.4751];

    map = L.map("map").setView(defaultLocation, 9);

    googleStreets = L.tileLayer('http://{s}.google.com/vt/lyrs=m&x={x}&y={y}&z={z}',{
    maxZoom: 20,
    subdomains:['mt0','mt1','mt2','mt3']
}).addTo(map);

    marker = L.marker(defaultLocation, { draggable: true }).addTo(map);

    // Click on map
    map.on("click", function (event) {
        marker.setLatLng(event.latlng);
        updateCoordinates(event.latlng);
    });

    // Drag marker
    marker.on("dragend", function () {
        updateCoordinates(marker.getLatLng());
    });
}

function updateCoordinates(location) {
    document.getElementById("latitude").value = location.lat;
    document.getElementById("longitude").value = location.lng;
}

function showOnMap(location) {
    if (!map || !marker) return;
    map.setView(location, 17);
    marker.setLatLng(location);
}

if (window.L) {
    initMap();
}

// GPS location
function getCurrentLocation() {
    const status = document.getElementById("locationStatus");

    if (!navigator.geolocation) {
        status.textContent = "GPS is not supported.";
        return;
    }

    status.textContent = "Getting your location...";

    navigator.geolocation.getCurrentPosition(
        function (position) {
            const location = {
                lat: position.coords.latitude,
                lng: position.coords.longitude
            };
            updateCoordinates(location);
            showOnMap(location);
            status.textContent = "Location detected successfully.";
        },
        function () {
            status.textContent = "Unable to get location. Please select manually.";
        },
        { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
}

document.getElementById("gpsButton")
    .addEventListener("click", getCurrentLocation);

// Join the address fields, then let the form submit normally
document.getElementById("locationForm")
    .addEventListener("submit", function () {
        document.getElementById("address").value =
            ["house", "street", "area", "city", "pincode"]
                .map(id => document.getElementById(id).value.trim())
                .join(", ");
    });