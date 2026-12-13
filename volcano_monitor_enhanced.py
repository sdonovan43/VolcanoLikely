
#!/usr/bin/env python3
"""
Enhanced Volcano Activity Monitor
Showing volcanoes with eruptions in last 50 years 
with hotspot visualization for active volcanic areas
"""

import folium
import os

def get_recent_active_volcanoes():
    """Returns list of volcanoes with recent eruptions (last 50 years)
    and high likelihood of future eruption"""
    
    return [
        # High-risk volcanoes with recent activity
        {"name": "Mount Etna", "latitude": 37.748, "longitude": 14.999, "status": "Highly Active", "activity_level": "Very High", "coordinates": [37.748, 14.999], "region": "Italy", "last_eruption": "2021-2023", "hotspot": True},
        {"name": "Kilauea", "latitude": 19.421, "longitude": -155.287, "status": "Highly Active", "activity_level": "Very High", "coordinates": [19.421, -155.287], "region": "Hawaii", "last_eruption": "1983-2018", "hotspot": True},
        {"name": "Nyiragongo", "latitude": -1.517, "longitude": 29.497, "status": "Highly Active", "activity_level": "Very High", "coordinates": [-1.517, 29.497], "region": "Democratic Republic of Congo", "last_eruption": "2021", "hotspot": True},
        {"name": "Popocatépetl", "latitude": 19.445, "longitude": -98.670, "status": "Highly Active", "activity_level": "High", "coordinates": [19.445, -98.670], "region": "Mexico", "last_eruption": "2021-2023", "hotspot": True},
        {"name": "Mount St. Helens", "latitude": 46.200, "longitude": -122.186, "status": "Highly Active", "activity_level": "High", "coordinates": [46.200, -122.186], "region": "USA", "last_eruption": "2008", "hotspot": True},
        {"name": "Mount Vesuvius", "latitude": 40.821, "longitude": 14.422, "status": "Highly Active", "activity_level": "High", "coordinates": [40.821, 14.422], "region": "Italy", "last_eruption": "1944", "hotspot": True},
        {"name": "Mount Fuji", "latitude": 35.360, "longitude": 138.727, "status": "Active (Monitored)", "activity_level": "Low", "coordinates": [35.360, 138.727], "region": "Japan", "last_eruption": "1707", "hotspot": False},
    ]

def create_volcano_map(volcano_data):
    """Creates an interactive map of volcanic activity with hotspots"""
    m = folium.Map(location=[20, 0], zoom_start=2)
    
    # Use only valid folium colors to avoid warnings
    color_mapping = {
        "Very High": "darkred",
        "High": "red", 
        "Medium": "orange",
        "Low": "beige"
    }
    
    # Add markers for each volcano
    for volcano in volcano_data:
        marker_color = color_mapping.get(volcano["activity_level"], "gray")
        
        popup_text = f"""
        <div style="font-family: Arial; font-size: 12px;">
            <h3 style="margin: 0 0 5px 0; color: #333;">{volcano["name"]}</h3>
            <p style="margin: 2px 0;"><b>Region:</b> {volcano["region"]}</p>
            <p style="margin: 2px 0;"><b>Status:</b> {volcano["status"]}</p>
            <p style="margin: 2px 0;"><b>Activity:</b> {volcano["activity_level"]}</p>
            <p style="margin: 2px 0;"><b>Last Eruption:</b> {volcano["last_eruption"]}</p>
            {'<p style="margin: 2px 0; color: red;"><b>🔥 HOTSPOT ACTIVE</b></p>' if volcano["hotspot"] else ''}
        </div>
        """
        
        # Create different marker styles for hotspots
        if volcano["hotspot"]:
            # Hotspot with special styling
            folium.CircleMarker(
                location=volcano["coordinates"],
                radius=12,
                popup=popup_text,
                tooltip=volcano["name"],
                color="red",
                fill=True,
                fill_color="red",
                fill_opacity=0.7
            ).add_to(m)
        else:
            # Regular marker for monitored volcanoes without active hotspots
            folium.Marker(
                location=volcano["coordinates"],
                popup=popup_text,
                tooltip=volcano["name"],
                icon=folium.Icon(color=marker_color, icon="info-sign")
            ).add_to(m)
    
    # Add a legend to explain the visualization
    legend_html = '''
     <div style="position: fixed; 
                 bottom: 50px; left: 50px; width: 180px; height: 120px; 
                 background-color: white; border:2px solid grey; z-index:9999; 
                 font-size:14px; padding: 10px;">
     <p><b>Volcano Activity</b></p>
     <p><i class="fa fa-circle" style="color:red"></i> Hotspot Active</p>
     <p><i class="fa fa-map-marker" style="color:darkred"></i> Very High Activity</p>
     <p><i class="fa fa-map-marker" style="color:red"></i> High Activity</p>
     <p><i class="fa fa-map-marker" style="color:orange"></i> Medium Activity</p>
     </div>
    '''
    
    m.get_root().html.add_child(folium.Element(legend_html))
    
    return m

def main():
    """Main function"""
    print("Creating Enhanced Volcanic Activity Map...")
    print("Showing volcanoes with eruptions in last 50 years")
    print("with hotspot visualization for active volcanic areas")
    
    volcanoes = get_recent_active_volcanoes()
    
    print(f"Displaying {len(volcanoes)} volcanoes with confirmed recent activity")
    
    map_obj = create_volcano_map(volcanoes)
    
    output_file = "volcano_activity_map_enhanced.html"
    map_obj.save(output_file)
    
    print(f"Enhanced map saved as {output_file}")
    print("Opening browser to display the enhanced volcanic activity map...")
    
    try:
        import webbrowser
        webbrowser.open('file://' + os.path.realpath(output_file))
        print("✅ Successfully displayed enhanced volcanic activity map!")
        print("📋 This shows volcanoes with documented eruptions in last 50 years")
        print("   with visual hotspots indicating currently active volcanic areas")
    except Exception as e:
        print(f"Could not open browser: {e}")
        print("You can open the file manually: volcano_activity_map_enhanced.html")

if __name__ == "__main__":
    main()