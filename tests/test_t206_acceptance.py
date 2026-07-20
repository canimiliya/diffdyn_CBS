def test_t206_does_not_add_search_integration():
    from diffguide_cbs.ppo import PPOActor
    assert not hasattr(PPOActor, "rank_search_nodes")
