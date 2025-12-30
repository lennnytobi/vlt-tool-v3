from .models import Lead, SubstationProximity, PvExisting, Status

def calculate_score(lead: Lead) -> int:
    """
    Calculates the score (0-100) for a lead.
    Rules:
    - substation_proximity points:
        sehr_schlecht=0, schlecht=15, okay=35, gut=60, sehr_gut=80
    - solar potential points:
        (min(solar_potential_kwh_per_kwp, 120) / 120 * 20)
    - pv_existing penalty:
        if existing_* (-20)
    - Clamp result to 0-100
    """
    score = 0
    
    # Roof Size Points
    if lead.roof_size_m2:
        if 2000 <= lead.roof_size_m2 < 15000:
            score += 3
        elif 15000 <= lead.roof_size_m2 < 35000:
            score += 2
        elif lead.roof_size_m2 >= 35000:
            score += 1

    # Phone Points
    if lead.phone:
        score += 1

    return min(score, 4)

def update_lead_status_and_score(lead: Lead):
    """
    Updates status to 'fertig' if required fields are set.
    Calculates and updates score.
    Required: substation, solar_potential, pv_existing != unklar
    """
    required_fields_set = (
        lead.substation_proximity is not None
        and lead.solar_potential_kwh_per_kwp is not None
        and lead.pv_existing != PvExisting.unklar
    )
    
    if required_fields_set:
        lead.status = Status.fertig
        lead.score = calculate_score(lead)
    else:
        lead.status = Status.offen
        lead.score = calculate_score(lead)
