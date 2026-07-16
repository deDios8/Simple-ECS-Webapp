import esper
import json
import time
import os
import random

# ============================================
# COMPONENTS (Data containers)
# ============================================

class Name:
    """Stores the name of an entity"""
    def __init__(self, name="Unnamed Entity"):
        self.name = name

class Type:
    """Stores the type of an entity (e.g., player, mob)"""
    def __init__(self, type="generic_mob"):
        self.type = type

class Position:
    """Stores the x, y coordinates of an entity"""
    def __init__(self, x=400, y=300):
        self.x = x
        self.y = y

class Velocity:
    """Stores movement speed"""
    def __init__(self, speed=2, min_speed=1, max_speed=5):
        self.speed = speed
        self.min_speed = min_speed
        self.max_speed = max_speed
        self.direction = []

class Appearance:
    """Stores visual properties"""
    def __init__(self, radius=30, sides=4, fill_color="blue", fill_opacity=0.5, border_color="white", border_thickness=2, border_opacity=0.5):
        self.radius = radius
        self.sides = sides
        self.fill_color = fill_color
        self.fill_opacity = fill_opacity
        self.border_color = border_color
        self.border_thickness = border_thickness
        self.border_opacity = border_opacity

class Player:
    """Marker component to identify the player entity"""
    def __init__(self, up="w", down="s", left="a", right="d"):
        self.keymap = {
            "move": {
                up: "up",
                down: "down",
                left: "left",
                right: "right"
            },
        }

class Behaviors:
    """Behavior component to determine movement"""
    def __init__(self):
        self.current_behavior = "wander"
        ## behavior changes is the percent chance of moving FROM the stated behavior TO the next behavior
        ## chances should add to 100
        self.behavior_changes = {
            "wander": {
                "wander": 93,
                "approach": 5,
                "flee": 2
            },
            "approach": {
                "approach": 80,
                "wander": 15,
                "flee": 5
            },
            "flee": {
                "flee": 85,
                "wander": 13,
                "approach": 2
            }
        }
        self.behavior_specifics = {
            "wander": {
                "speed_change": -1,
                "turning": 2
            },
            "approach": {
                "speed_change": 2,
            },
            "flee": {
                "speed_change": 2,
            }
        }


# ============================================
# PROCESSORS (Logic systems)
# ============================================

class InputProcessor(esper.Processor):
    def __init__(self):
        super().__init__()
        self.current_input = []

    def process(self, **kwargs):
        self.current_input = self.read_client_request()

        for ent, (player, vel) in esper.get_components(Player, Velocity):
            # Build set of active directions from all pressed keys
            active_directions = set()
            for key in self.current_input:
                if key in player.keymap.get("move", {}):
                    active_directions.add(player.keymap["move"][key])
            vel.direction = active_directions

    @staticmethod
    def read_client_request():
        try:
            with open('client_request.json', 'r') as file:
                client_data = json.load(file)
                return client_data.get('key', [])
        except (FileNotFoundError, json.JSONDecodeError):
            return []


class BehaviorProcessor(esper.Processor):
    def __init__(self):
        super().__init__()

    def process(self, **kwargs):
        for ent, (behaviors, mob_pos, mob_vel) in esper.get_components(Behaviors, Position, Velocity):
            current_behavior = behaviors.current_behavior
            behavior_choices = behaviors.behavior_changes.get(current_behavior, current_behavior)
            choice_chance = random.randrange(1,100,1)

            for behavior_candidate in list(behaviors.behavior_specifics.keys()):
                candidate_percent = behavior_choices.get(behavior_candidate, 0)
                if choice_chance < candidate_percent:
                    behaviors.current_behavior = behavior_candidate
                    break
                else:
                    choice_chance -= candidate_percent

            behavior_specifics = behaviors.behavior_specifics[behaviors.current_behavior]
            match behaviors.current_behavior:
                case "wander":
                    self.speed_change(mob_vel, behavior_specifics)
                    dir_possible = [
                        ["up"],
                        ["right", "up"],
                        ["right"],
                        ["down", "right"],
                        ["down"],
                        ["down", "left"],
                        ["left"],
                        ["left", "up"]
                    ]
                    prev_dir_index = dir_possible.index(sorted(mob_vel.direction)) if mob_vel.direction else 0
                    change_dir_index = random.randrange(-behavior_specifics["turning"],behavior_specifics["turning"],1)
                    new_dir_index = max(min(prev_dir_index + change_dir_index,7),0)
                    mob_vel.direction = dir_possible[new_dir_index].copy()
                case "approach":
                    self.speed_change(mob_vel, behavior_specifics)
                    self.dir_relative_to_player(mob_pos, mob_vel, behaviors.current_behavior)
                case "flee":
                    self.speed_change(mob_vel, behavior_specifics)
                    self.dir_relative_to_player(mob_pos, mob_vel, behaviors.current_behavior)
                    
    def speed_change(self, mob_vel, behavior_specifics):
        mob_vel.speed += behavior_specifics["speed_change"]
        mob_vel.speed = max(min(mob_vel.speed,mob_vel.max_speed),mob_vel.min_speed)

    def dir_relative_to_player(self, mob_pos, mob_vel, approach_or_flee):
        dist_from_nearest_player = float('inf')
        closest_player_ent = 0
        for ent, (_, pl_position) in esper.get_components(Player, Position):
            dist_from_player = ((pl_position.x - mob_pos.x)**2+(pl_position.y - mob_pos.y)**2) ** 0.5
            if dist_from_player < dist_from_nearest_player:
                dist_from_nearest_player = dist_from_player
                closest_player_ent = ent
        pl_position = esper.try_component(closest_player_ent, Position)

        if pl_position.y == mob_pos.y:
            while "up" in mob_vel.direction: mob_vel.direction.remove("up")
            while "down" in mob_vel.direction: mob_vel.direction.remove("down")
        elif ((approach_or_flee == "approach" and pl_position.y > mob_pos.y) or
            (approach_or_flee == "flee" and pl_position.y < mob_pos.y)):
            if "down" not in mob_vel.direction: mob_vel.direction.append("down")
            while "up" in mob_vel.direction: mob_vel.direction.remove("up")
        else:
            if "up" not in mob_vel.direction: mob_vel.direction.append("up")
            while "down" in mob_vel.direction: mob_vel.direction.remove("down")
        if pl_position.x == mob_pos.x:
            while "left" in mob_vel.direction: mob_vel.direction.remove("left")
            while "right" in mob_vel.direction: mob_vel.direction.remove("right")
        elif ((approach_or_flee == "approach" and pl_position.x > mob_pos.x) or
            (approach_or_flee == "flee" and pl_position.x < mob_pos.x)):
            if "right" not in mob_vel.direction: mob_vel.direction.append("right")
            while "left" in mob_vel.direction: mob_vel.direction.remove("left")
        else:
            if "left" not in mob_vel.direction: mob_vel.direction.append("left")
            while "right" in mob_vel.direction: mob_vel.direction.remove("right")


class MovementProcessor(esper.Processor):
    """Handles movement based on entity velocity"""
    
    def __init__(self):
        super().__init__()
    
    def process(self, **kwargs):
        # Process all entities that have both Position and Velocity components
        for ent, (pos, vel) in esper.get_components(Position, Velocity):
            if vel.direction:
                speed_temp = vel.speed
                # Move based on all active directions (allows diagonal movement)
                if (('up' in vel.direction or 'down' in vel.direction) and 
                    ('left' in vel.direction or 'right' in vel.direction)):
                    speed_temp = int(vel.speed / (2 ** 0.5))  # Adjust speed for diagonal movement
                if 'up' in vel.direction:
                    pos.y -= speed_temp  # Move up (y decreases)
                if 'down' in vel.direction:
                    pos.y += speed_temp  # Move down (y increases)
                if 'left' in vel.direction:
                    pos.x -= speed_temp  # Move left
                if 'right' in vel.direction:
                    pos.x += speed_temp  # Move right
                
                # Keep the circle on screen (800x600)
                pos.x = int(max(50, min(750, pos.x)))
                pos.y = int(max(50, min(550, pos.y)))


# ============================================
# I/O Helper Functions
# ============================================

def init_client_request_file():
    # Initialize JSON output file if it don't exist
    if not os.path.exists('client_request.json'):
        with open('client_request.json', 'w') as f:
            json.dump({"key": []}, f)

def load_previous_session():
    if os.path.exists('session_state.json'):
        try:
            with open('session_state.json', 'r') as f:
                session_data = json.load(f)
                return session_data
        except (json.JSONDecodeError, IOError):
            pass

def load_default_session():
    session_data = {
        0: {
            "name": "player",
            "type": "player",
            "position": {
                "x": 400,
                "y": 300,
            },
            "speed": 5,
            "appearance": {
                "radius": 30,
                "sides": 4,
                "fill_color": "dodgerblue",
                "fill_opacity": 1,
                "border_color": "white",
                "border_thickness": 2,
                "border_opacity": 0.5
            },
        },
    }
    return session_data

def build_session_esper(session_data):
    mobs = session_data.get('mobs', {})
    for mob_key in mobs:
        mob_data = mobs[mob_key]
        # print(f"mob {mob_key} = {mob_data}")
        esper.create_entity(
            Name(mob_data.get('name', f'mob_{mob_key}')),
            Type(mob_data.get('type', 'generic_mob')),
            Player() if mob_data.get('type').lower() == 'player' else Behaviors(),
            Position(mob_data['position']['x'], mob_data['position']['y']),
            Velocity(mob_data.get('speed', 5)),
            Appearance(
                radius=mob_data['appearance'].get('radius', 30),
                sides=mob_data['appearance'].get('sides', 4),
                fill_color=mob_data['appearance'].get('fill_color', 'dodgerblue'),
                fill_opacity=mob_data['appearance'].get('fill_opacity', 1),
                border_color=mob_data['appearance'].get('border_color', 'white'),
                border_thickness=mob_data['appearance'].get('border_thickness', 2),
                border_opacity=mob_data['appearance'].get('border_opacity', 0.5)
            )
        )

def write_state():
    game_state = {"mobs": {}}
    for mob, (name, type, pos, appear) in esper.get_components(Name, Type, Position, Appearance):

        game_state["mobs"][mob] = {
            "name": name.name if name else f"mob_{mob}",
            "type": type.type,
            "position": {
                "x": pos.x,
                "y": pos.y
            },
            "appearance": {
                "radius": appear.radius,
                "sides": appear.sides,
                "fill_color": appear.fill_color,
                "fill_opacity": appear.fill_opacity,
                "border_color": appear.border_color,
                "border_thickness": appear.border_thickness,
                "border_opacity": appear.border_opacity,
            }
        }
    
    with open('session_state.json', 'w') as file:
        json.dump(game_state, file, indent=2)

# ============================================
# MAIN GAME LOOP
# ============================================

def main():
    print("🎮 Starting game server thread...")
    
    init_client_request_file()

    if not (session_state := load_previous_session()):
        session_state = load_default_session()
    build_session_esper(session_state)

    esper.add_processor(InputProcessor(), priority=5)
    esper.add_processor(BehaviorProcessor(), priority=5)
    esper.add_processor(MovementProcessor(), priority=3)
    
    print("✅ Game loop running... Press Ctrl+C to stop")
    
    try:
        while True:
            esper.process()
            write_state()
            time.sleep(1/60)    
    except KeyboardInterrupt:
        print("\n=== Game Server Stopped ===")

if __name__ == "__main__":
    main()
