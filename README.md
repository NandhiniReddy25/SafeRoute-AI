# SafeRoute AI 🚦
### AI-Based Dynamic Road Accident Risk Prediction & Safe Route Recommendation System

SafeRoute AI is an intelligent road safety application designed to predict road accident risk and recommend safer routes for users in Hyderabad, Telangana.

The system uses historical road accident data, accident black spot information, road network data and risk-based route analysis to help users identify potentially dangerous road locations and choose safer travel routes.

## 🎯 Problem Statement

Traditional navigation systems primarily focus on finding the shortest or fastest route. However, they may not consider historical accident-prone locations while recommending routes.

SafeRoute AI aims to address this problem by incorporating accident risk information into route recommendation, helping users make more informed travel decisions.

## 🎯 Objectives

- Identify accident-prone locations using historical accident data.
- Predict road accident risk levels.
- Analyze road networks and accident black spots.
- Calculate route risk based on accident-prone road segments.
- Recommend safer alternative routes.
- Visualize road accident risk information on a map.

## ✨ Key Features

- **Accident Risk Prediction:** Estimates road accident risk using historical accident information.
- **Black Spot Identification:** Identifies accident-prone locations in Hyderabad.
- **Risk Visualization:** Displays different road risk levels using map-based visualization.
- **Safe Route Recommendation:** Helps users identify routes with lower accident risk.
- **Route Analysis:** Considers distance and accident risk during route evaluation.
- **Map-Based Interface:** Provides a visual representation of locations and routes.

## 🛠️ Technologies Used

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Backend | FastAPI |
| Machine Learning | Python-based prediction and risk analysis |
| Routing | NetworkX, OSMnx |
| Geospatial Processing | GeoPandas, Shapely, PyProj |
| Frontend | Project frontend implementation |
| Data Processing | Pandas, NumPy |
| API Testing | FastAPI  |

## 📊 Dataset

The project uses road accident and black spot information related to Hyderabad, Telangana.

The accident black spot dataset was prepared using available Telangana Police accident information.

The processed dataset includes:
- Accident-prone location details.
- Geographic coordinates (latitude and longitude).
- Historical accident information.
- Predicted accident risk scores.
- Risk categories such as LOW, MEDIUM and HIGH.

## ⚙️ Proposed Methodology

1. **Data Collection:** Collect historical road accident and black spot information.
2. **Data Preprocessing:** Extract, clean and organize accident records.
3. **Geocoding:** Associate accident-prone locations with geographic coordinates.
4. **Road Network Generation:** Obtain and process the road network for route analysis.
5. **Risk Prediction:** Estimate accident risk using historical accident information.
6. **Risk Assignment:** Associate accident risk information with nearby road segments.
7. **Route Calculation:** Analyze possible routes using distance and accident risk.
8. **Visualization:** Display route information and risk levels through the application interface.

## 🏗️ Project Structure

```text
SafeRoute-AI/
│
├── backend/
│   └── Backend application files
│
├── frontend/
│   └── Frontend application files
│
├── data/
│   └── Accident and road network datasets
│
├── models/
│   └── Prediction model files
│
├── accident_map.py
├── api.py
├── assign_risk_to_roads.py
├── build_road_risk_dataset.py
├── create_dataset.py
│
└── README.md
```

## 🚀 Installation and Execution

### 1. Clone the Repository

```bash
git clone https://github.com/NandhiniReddy25/SafeRoute-AI.git
```

### 2. Navigate to the Project Folder

```bash
cd SafeRoute-AI
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 4. Install Dependencies

Install the project dependencies using the provided requirements file, if included:

```bash
pip install -r requirements.txt
```

### 5. Run the Application

Start the backend using the project's configured FastAPI entry point.

Once the backend is running, access the API documentation at:

```text
http://127.0.0.1:8000/docs
```

Follow the frontend setup instructions according to its implementation.

## 🌟 Advantages

- Helps identify accident-prone road locations.
- Considers accident risk during route recommendation.
- Provides visual road safety information.
- Supports informed route selection.
- Combines geospatial analysis with accident risk prediction.

## 🔮 Future Enhancements

- Integration of real-time traffic information.
- Live accident and road condition updates.
- Mobile application development.
- More advanced accident risk prediction models.
- Expansion to additional cities and regions.

## 👩‍💻 Project Information

**Project Name:** SafeRoute AI

**GitHub:** [NandhiniReddy25/SafeRoute-AI](https://github.com/NandhiniReddy25/SafeRoute-AI)

---

*SafeRoute AI aims to make everyday travel safer through data-driven road accident risk analysis and safer route recommendations.*
