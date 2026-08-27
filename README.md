# Volcano Activity Monitor

An advanced application that monitors and displays current volcanic activity and hotspot data across the world on an interactive map.

## Features

- **Global Coverage**: Monitors volcanoes from around the world including major active, dormant, and potentially active volcanoes
- **Multi-Level Activity Indicators**: Real-time activity status with color-coded visualization
- **Detailed Volcanic Information**: Comprehensive data about each volcano's characteristics and activity
- **Interactive Map Visualization**: Click on markers for detailed volcano information
- **Activity Dashboard**: Summary statistics of monitored volcanic activity

## What This Application Can Do

1. **Real-time Monitoring**: (simulated) Displays current volcanic activity status with thermal and seismic data
2. **Global Coverage**: Shows active volcanoes worldwide including:
   - Mount Vesuvius (Italy)
   - Mount Fuji (Japan) 
   - Mount Etna (Italy)
   - Mount St. Helens (USA)
   - Kilauea (Hawaii)
   - Popocatépetl (Mexico)
   - Nyiragongo (Democratic Republic of Congo)
   - Mount Krakatoa (Indonesia)

3. **Activity Levels**: 
   - Very High (active with significant volcanic activity)
   - High (regular monitoring needed)
   - Medium (occasional monitoring)
   - Low (minimal activity)
   - Dormant (inactive but potentially active)

4. **Data Visualization**: 
   - Interactive heat map with real-time indicators
   - Color-coded markers for different activity levels
   - Detailed popup windows with volcano characteristics

## Installation

1. Install required dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Run the application:
   ```
   python app_enhanced.py
   ```

## Usage

The application will automatically:
1. Fetch volcanic activity data from simulated sensors
2. Generate an interactive HTML map
3. Open the map in your default browser

## Technologies Used

- Python 3.13
- Folium (for interactive mapping)
- Requests (for API data fetching) 
- Matplotlib and Plotly (for additional data visualization)

## Future Enhancements

In a production implementation, this application could integrate with real APIs such as:
- USGS Volcanic Activity Notifications
- Global Volcanism Program (GVP) data
- ORNL Volcano Database
- Real-time seismic and thermal sensors
- Satellite monitoring data

## Data Sources for Real Implementation

This demo uses sample data. A full implementation would integrate with:
1. US Geological Survey (USGS) Volcano Hazards Program API
2. Global Volcanism Program (GVP) database
3. NASA Earth Observatory satellite data
4. Real-time seismic monitoring networks

## Map Features

The interactive map displays:
- Volcano locations around the world
- Color-coded activity levels (red for high, orange for medium, etc.)
- Detailed information popup when clicking on any volcano
- Interactive legend and controls
- Responsive design for different screen sizes

## Contributing

This is an open-source project that can be enhanced with real volcanic data APIs. We welcome contributions to make it more accurate and useful for volcanic monitoring.

## License

MIT License - feel free to use and modify for your needs.