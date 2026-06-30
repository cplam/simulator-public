def _to_float(value):
    try:
        return float(value)
    except Exception:
        return None


def get_happiness_scores(agent):
    """Return list of happiness scores from short- and long-term memories."""
    happiness_levels = []
    for memory in agent.memory_stream["short_term_memory"]:
        if 'happiness' in memory:
            val = _to_float(memory.get('happiness'))
            if val is not None:
                happiness_levels.append(val)

    for memory in agent.memory_stream["long_term_memory"]:
        if 'happiness' in memory:
            val = _to_float(memory.get('happiness'))
            if val is not None:
                happiness_levels.append(val)

    return happiness_levels


def get_relationship_scores(agent):
    """Return list of relationship scores for the agent."""
    relationship_scores = []
    for relationship in agent.relationships.values():
        val = _to_float(relationship.get('relationship_score'))
        if val is not None:
            relationship_scores.append(val)
    return relationship_scores


def calculate_mean(values):
    if not values:
        return 0.0
    return sum(values) / len(values)


def calculate_variance(values):
    if len(values) < 2:
        return 0.0
    mean_value = calculate_mean(values)
    return sum((v - mean_value) ** 2 for v in values) / (len(values) - 1)


def calculate_happiness_variance(agent):
    """
    Calculate the variance of happiness levels in the agent's memories.
    A higher variance may indicate more emotional instability.
    """
    happiness_levels = get_happiness_scores(agent)
    return calculate_variance(happiness_levels)

def calculate_relationship_variance(agent):
    """
    Calculate the stability of the agent's relationships based on the variance of relationship scores.
    A higher variance may indicate more volatile relationships.
    """
    relationship_scores = get_relationship_scores(agent)
    return calculate_variance(relationship_scores)


def calculate_happiness_mean(agent):
    return calculate_mean(get_happiness_scores(agent))


def calculate_relationship_mean(agent):
    return calculate_mean(get_relationship_scores(agent))