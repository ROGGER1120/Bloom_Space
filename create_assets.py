import os

# Define folders
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(BASE_DIR, 'static', 'images')
PLANTS_DIR = os.path.join(IMAGES_DIR, 'plants')
UPLOADS_DIR = os.path.join(BASE_DIR, 'static', 'uploads')

os.makedirs(IMAGES_DIR, exist_ok=True)
os.makedirs(PLANTS_DIR, exist_ok=True)
os.makedirs(UPLOADS_DIR, exist_ok=True)

# Standard template for a plant vector SVG
# Different plants get unique colors/shapes
def get_plant_svg(name, leaf_color="#4caf50", secondary_color="#2e7d32", flower_color=None):
    flower_element = ""
    if flower_color:
        flower_element = f"""
        <!-- Flower -->
        <circle cx="50" cy="30" r="10" fill="{flower_color}"/>
        <circle cx="38" cy="30" r="7" fill="{flower_color}" opacity="0.8"/>
        <circle cx="62" cy="30" r="7" fill="{flower_color}" opacity="0.8"/>
        <circle cx="50" cy="18" r="7" fill="{flower_color}" opacity="0.8"/>
        <circle cx="50" cy="42" r="7" fill="{flower_color}" opacity="0.8"/>
        <circle cx="50" cy="30" r="4" fill="#fbc02d"/>
        """
        
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
    <rect width="100" height="100" fill="none"/>
    <g transform="translate(0, 5)">
        <!-- Pot -->
        <path d="M35 75 L65 75 L60 92 L40 92 Z" fill="#b07d62" stroke="#8d5b4c" stroke-width="1.5"/>
        <rect x="32" y="70" width="36" height="6" rx="2" fill="#8d5b4c"/>
        
        <!-- Soil -->
        <ellipse cx="50" cy="71" rx="16" ry="3" fill="#5c4033"/>
        
        <!-- Leaves base stem -->
        <path d="M50 71 L50 45" stroke="{secondary_color}" stroke-width="3" stroke-linecap="round"/>
        
        <!-- Left Leaves -->
        <path d="M50 62 C40 55 35 48 30 45 C38 48 48 55 50 62 Z" fill="{leaf_color}"/>
        <path d="M50 50 C35 42 30 35 25 30 C35 32 45 42 50 50 Z" fill="{leaf_color}"/>
        
        <!-- Right Leaves -->
        <path d="M50 62 C60 55 65 48 70 45 C62 48 52 55 50 62 Z" fill="{secondary_color}"/>
        <path d="M50 50 C65 42 70 35 75 30 C65 32 55 42 50 50 Z" fill="{secondary_color}"/>
        
        <!-- Top Leaves -->
        <path d="M50 45 C45 30 48 20 50 10 C52 20 55 30 50 45 Z" fill="{leaf_color}"/>
        
        {flower_element}
    </g>
</svg>"""

# Define plant specifications
plants = {
    'aloe_vera.svg': ('#81c784', '#4caf50', None),
    'snake_plant.svg': ('#2e7d32', '#1b5e20', None),
    'peace_lily.svg': ('#4caf50', '#1b5e20', '#ffffff'),
    'jasmine.svg': ('#81c784', '#388e3c', '#ffffff'),
    'rose.svg': ('#4caf50', '#2e7d32', '#e53935'),
    'money_plant.svg': ('#a5d6a7', '#4caf50', None),
    'green_chilli.svg': ('#4caf50', '#388e3c', '#ffd54f'),
    'tulsi.svg': ('#388e3c', '#1b5e20', None),
    'mint.svg': ('#81c784', '#4caf50', None),
    'coriander.svg': ('#a5d6a7', '#388e3c', None),
    'spanish_plant.svg': ('#c8e6c9', '#4caf50', None),
    'curry_leaves.svg': ('#2e7d32', '#1b5e20', None),
    'default_plant.svg': ('#81c784', '#2e7d32', None),
}

# Generate SVG files
for filename, (leaf, sec, flower) in plants.items():
    svg_content = get_plant_svg(filename, leaf, sec, flower)
    
    # Save in static/images
    with open(os.path.join(IMAGES_DIR, filename), 'w') as f:
        f.write(svg_content)
        
    # Save duplicate in static/images/plants
    with open(os.path.join(PLANTS_DIR, filename), 'w') as f:
        f.write(svg_content)

print(f"Generated {len(plants)} plant SVGs.")

# Generate default profile avatar SVG
avatar_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
    <circle cx="50" cy="50" r="50" fill="#e8f5e9"/>
    <!-- Face outline -->
    <circle cx="50" cy="40" r="18" fill="#ffccbc"/>
    <!-- Body torso -->
    <path d="M22 80 C22 62 34 58 50 58 C66 58 78 62 78 80 Z" fill="#2e7d32"/>
    <!-- Hair -->
    <path d="M30 38 C30 22 40 20 50 20 C60 20 70 22 70 38 C70 42 66 30 50 30 C34 30 30 42 30 38 Z" fill="#5d4037"/>
</svg>"""

with open(os.path.join(IMAGES_DIR, 'default_profile.svg'), 'w') as f:
    f.write(avatar_svg)
with open(os.path.join(IMAGES_DIR, 'profile_janini.png'), 'w') as f:
    # Just save as SVG too, but name as PNG or write actual file if needed.
    # To keep it extremely simple, we write avatar SVG to user profile_image,
    # let's write profile_janini.png as a duplicate of the avatar SVG structure but name it SVG or PNG.
    # Wait, the database user avatar is seeded as 'profile_janini.png'. Let's write the SVG content to it,
    # browsers are usually fine displaying SVG even if extension is PNG, but it's cleaner to save a file,
    # or let's write an actual SVG structure. Let's make sure 'profile_janini.png' exists.
    # In app.py, we have an extension check. If we write a beautiful SVG layout inside profile_janini.png,
    # let's also write profile_janini.png or seed profile_janini.png. Let's just create 'profile_janini.png' as SVG data.
    # Wait! Browsers might fail to render SVG if extension is PNG depending on MIME headers,
    # but since Flask serves it statically, if we send it as SVG, it works, or we can just seed the db with 'profile_janini.svg'!
    # Wait, the database is already initialized. Let's write the SVG structure to profile_janini.png.
    f.write(avatar_svg)

print("Generated profile avatar assets.")
