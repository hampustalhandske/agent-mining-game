from src.agent import Agent

_agent = Agent()

def agent_logic(game_map, position, energy):
    """
    Wrapper function that the game calls.
    Delegates to the persistent agent instance.
    """
    return _agent(game_map, position, energy)