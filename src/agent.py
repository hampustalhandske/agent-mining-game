

class Agent:
    """
    A persistent agent that maintains memory across multiple game calls.
    
    The game will create one instance and keep calling it with new map/position/energy.
    Use this class to:
    - Remember visited locations
    - Track found gold deposits
    - Store pathfinding data
    - Maintain search state
    """
    
    def __init__(self):
        """Initialize the agent with any persistent memory."""
        self.visited = set()  # Track explored positions
        self.gold_locations = set()  # Remember where we found gold
        self.current_target = None  # Where we're trying to go
        self.path = []  # Current planned path to target
        self.blocks = {
            'empty': (1, 0),    # Empty space
            'dirt': (2, 0),  # Wall
            'stone': (4, 0),   # Gold deposit
            'deepslate': (10, 0),
            "stone_gold": (4, 5),
            "deepslate_gold": (10, 5),
            "boundary": (1, 0),
            "zombie": (50, 0),
        }
        self.dimensions = (0, 0)  # To be set on first call

        self.gold_positions = set()  # Remember positions of gold found
        self.deepslate_gold_positions = set()  # Remember positions of deepslate gold found
        self.initialized = False  # Track if setup has run
        self.path = []
        self.current_target = None
        self.history = []  # Keep track of past positions

    def __call__(self, game_map, position, energy):
        """
        Called each turn. Must return an action: 'W', 'A', 'S', 'D', or 'I'
        
        Args:
            game_map: 2D list of block types
            position: (x, y) tuple of agent position
            energy: current energy available
            
        Returns:
            str: Next action ('W'=up, 'A'=left, 'S'=down, 'D'=right, 'I'=idle)
        """

        if not self.initialized:
            self.setup(game_map, position, energy)
            self.dimensions = (len(game_map[0]), len(game_map))
            self.initialized = True

        # # Check for zombies in 3x3 block around miner
        # zombie_pos = self.find_zombie_nearby(position, game_map)
        # if zombie_pos:
        #     # Move away from zombie
        #     escape_dir = self.get_escape_direction(position, zombie_pos)
        #     return escape_dir

        # Path is empty - find path to ANY reachable gold
        path = self.a_star(position, game_map)

        if not path:
            return 'I'  # Idle if no path
    
        # ## See if the miner is stuck:
        if len(self.history) >= 4 and position == self.history[-1] == self.history[-3] and self.history[-4] == self.history[-2]:
            # Stuck in oscillation loop - find the direction causing the loop and avoid it
            new_pos = path.pop(0)
            block = game_map[new_pos[0]][new_pos[1]]
            new_x, new_y = new_pos
            # Figure out which direction we keep trying
            looping_direction = ''

            match (new_x - position[0], new_y - position[1]):
                case (-1, 0):
                    looping_direction = 'A'
                case (1, 0):
                    looping_direction = 'D'
                case (0, -1):
                    looping_direction = 'W'
                case (0, 1):
                    looping_direction = 'S'
                
            
            # Find A* path but exclude that direction
            path = self._a_star_exclude_direction(position, game_map, looping_direction)
            if not path:
                return 'I'  # Still no path, idle

        new_pos = path.pop(0)
        block = game_map[new_pos[0]][new_pos[1]]
        new_x, new_y = new_pos
        best_dir = ''
        match (new_x - position[0], new_y - position[1]):
            case (-1, 0):
                best_dir = 'A'
            case (1, 0):
                best_dir = 'D'
            case (0, -1):
                best_dir = 'W'
            case (0, 1):
                best_dir = 'S'
        
        if block == 'stone_gold' or block == 'deepslate_gold':
            self.gold_positions.discard((new_x, new_y))
            self.current_target = None  # Reset target after collecting gold
        self.history.append( (new_x, new_y) )

        return best_dir

    
    def manhattan(self, pos1, pos2):
        """Manhattan distance between two positions"""
        return abs(pos1[0] - pos2[0]) + abs(pos1[1] - pos2[1])
    
    
    def reconstruct_path(self, parent, goal):
        """Reconstruct path from start to goal using parent map"""
        path = []
        current = goal
        while current in parent:
            path.append(current)
            current = parent[current]
        path.reverse()
        return path

    def get_neighbors(self, pos, game_map):
        x, y = pos
        neighbors = []
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # left, right, up, down
        for dx, dy in directions:
            nx, ny = x + dx, y + dy
            if 0 <= nx < len(game_map) and 0 <= ny < len(game_map[0]):
                neighbors.append((nx, ny))
        
        return neighbors

    def setup(self, game_map, position, energy):
        """
        One-time setup logic for the agent.
        Called on the first invocation of __call__.
        """
        for x in range(len(game_map)):  # x = column index
            for y in range(len(game_map[0])):   # y = row index
                block = game_map[x][y]
                if block == 'stone_gold' or block == 'deepslate_gold':
                    self.gold_positions.add((x, y))


    def block_cost(self, block_type):
        """Return movement cost for a given block type."""
        cost, reward = self.blocks.get(block_type)
        return cost - reward



        
    def a_star(self, start, game_map):
        """Find path to ANY reachable gold"""
        
        OPEN = {start}
        CLOSED = set()
        g_score = {start: 0}
        parent = {}
        
        while OPEN:
            current = min(OPEN, key=lambda pos: g_score[pos] + self.h(pos))
            
            # Check if current IS a gold (instead of == goal)
            if game_map[current[0]][current[1]] in ['stone_gold', 'deepslate_gold']:
                return self.reconstruct_path(parent, current)
            
            OPEN.remove(current)
            CLOSED.add(current)
            
            # Check all neighbors
            for neighbor in self.get_neighbors(current, game_map):
                if neighbor in CLOSED:
                    continue
                
                # Cost to move to neighbor
                block = game_map[neighbor[0]][neighbor[1]]
                cost = self.block_cost(block)
                new_g = g_score[current] + cost
                
                # If better path found
                if neighbor not in OPEN or new_g < g_score.get(neighbor, float('inf')):
                    parent[neighbor] = current
                    g_score[neighbor] = new_g
                    OPEN.add(neighbor)
        
        return []

    def _get_looping_direction(self, position):
        """Determine which direction keeps causing the loop."""
        if len(self.history) >= 2:
            prev_pos = self.history[-2]
            dx = position[0] - prev_pos[0]
            dy = position[1] - prev_pos[1]
            
            if dx == -1:
                return 'A'
            elif dx == 1:
                return 'D'
            elif dy == -1:
                return 'W'
            elif dy == 1:
                return 'S'
        return None

    def _a_star_exclude_direction(self, start, game_map, exclude_direction):
        """A* that finds path but first step cannot be in the excluded direction."""
        OPEN = {start}
        CLOSED = set()
        g_score = {start: 0}
        parent = {}
        
        while OPEN:
            current = min(OPEN, key=lambda pos: g_score[pos] + self.h(pos))
            
            # Check if current IS a gold
            if game_map[current[0]][current[1]] in ['stone_gold', 'deepslate_gold']:
                path = self.reconstruct_path(parent, current)
                # Make sure first step isn't the looping direction
                if path and self._get_direction(start, path[0]) == exclude_direction:
                    # Skip this gold, find another
                    CLOSED.add(current)
                    continue
                return path
            
            OPEN.remove(current)
            CLOSED.add(current)
            
            for neighbor in self.get_neighbors(current, game_map):
                if neighbor in CLOSED:
                    continue
                
                # If this is the first step from start, skip if it's the looping direction
                if current == start and self._get_direction(start, neighbor) == exclude_direction:
                    continue
                
                block = game_map[neighbor[0]][neighbor[1]]
                cost = self.block_cost(block)
                new_g = g_score[current] + cost
                
                if neighbor not in OPEN or new_g < g_score.get(neighbor, float('inf')):
                    parent[neighbor] = current
                    g_score[neighbor] = new_g
                    OPEN.add(neighbor)
        
        return []

    def _get_direction(self, pos1, pos2):
        """Get direction from pos1 to pos2."""
        dx = pos2[0] - pos1[0]
        dy = pos2[1] - pos1[1]
        
        if dx == -1:
            return 'A'
        elif dx == 1:
            return 'D'
        elif dy == -1:
            return 'W'
        elif dy == 1:
            return 'S'
        return None


    def h(self, pos):
        """Heuristic: distance to closest gold"""
        if not self.gold_positions:
            return float('inf')
        return min(self.manhattan(pos, gold) for gold in self.gold_positions)
    
# Global instance - created once and reused
