# setup_database.py
# Run this ONCE to initialize your database structure

# enhanced_setup_database.py
import os
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, firestore
from dotenv import load_dotenv

load_dotenv()

def setup_enhanced_priority_database():
    """Initialize database with enhanced AI-powered priority system"""
    
    # Initialize Firebase
    cred = credentials.Certificate("ServiceAccountKey.json")
    if not firebase_admin._apps:
        firebase_admin.initialize_app(cred)
    
    db = firestore.client()
    
    print("🔥 Setting up Enhanced AI Priority Database...")
    
    # 1. Enhanced Priority Categories with AI factors
    categories = [
        {
            "category_id": "electrical",
            "base_priority": 9,  # High because of safety
            "urgency_keywords": {
                "critical": ["sparking", "fire", "burning smell", "shock", "electrocution", "power outage", "no electricity"],
                "high": ["flickering lights", "tripping circuit", "socket not working", "partial power loss"],
                "medium": ["light bulb out", "dimmer not working", "switch loose"],
                "low": ["outlet cover missing", "light switch sticky"]
            },
            "safety_multiplier": 2.0,  # Double priority for safety issues
            "dependency_factor": 1.8,   # Electrical affects many other systems
            "estimated_resolution": {
                "critical": "30 minutes - 2 hours",
                "high": "2-6 hours", 
                "medium": "4-12 hours",
                "low": "1-3 days"
            },
            "requires_specialist": True,
            "cost_factor": 1.5  # More expensive repairs
        },
        {
            "category_id": "plumbing", 
            "base_priority": 7,
            "urgency_keywords": {
                "critical": ["flooding", "burst pipe", "sewage backup", "no water", "leak ceiling"],
                "high": ["toilet overflowing", "sink backing up", "hot water not working", "pipe leak"],
                "medium": ["slow drain", "dripping faucet", "toilet running", "low water pressure"],
                "low": ["squeaky faucet", "toilet seat loose", "shower head clogged"]
            },
            "safety_multiplier": 1.6,  # Water damage can be serious
            "dependency_factor": 1.4,   # Affects daily living
            "estimated_resolution": {
                "critical": "1-3 hours",
                "high": "3-8 hours",
                "medium": "6-24 hours", 
                "low": "1-2 days"
            },
            "requires_specialist": False,
            "cost_factor": 1.2
        },
        {
            "category_id": "hvac",
            "base_priority": 6,
            "urgency_keywords": {
                "critical": ["no heating winter", "gas smell", "carbon monoxide", "system failure"],
                "high": ["no cooling summer", "strange noises", "not turning on", "filter clogged"],
                "medium": ["uneven temperature", "thermostat issues", "vent blocked"],
                "low": ["minor noise", "remote not working", "cleaning needed"]
            },
            "safety_multiplier": 1.8,  # Gas/heating safety concerns
            "dependency_factor": 1.2,   # Comfort issue
            "seasonal_multiplier": {
                "winter_heating": 2.0,
                "summer_cooling": 1.8,
                "spring_fall": 1.0
            },
            "estimated_resolution": {
                "critical": "2-4 hours",
                "high": "4-12 hours",
                "medium": "1-2 days",
                "low": "2-5 days"
            },
            "requires_specialist": True,
            "cost_factor": 1.4
        },
        {
            "category_id": "security",
            "base_priority": 8,
            "urgency_keywords": {
                "critical": ["door won't lock", "window broken", "security breach", "key stuck"],
                "high": ["lock difficult", "door handle loose", "intercom not working"],
                "medium": ["buzzer quiet", "peephole cloudy", "doormat worn"],
                "low": ["door squeak", "threshold scuffed"]
            },
            "safety_multiplier": 2.2,  # Security is critical
            "dependency_factor": 1.6,   # Affects everyone's safety
            "time_multiplier": {
                "night": 1.5,    # More urgent at night
                "weekend": 1.3,  # Harder to fix on weekends
                "business_hours": 1.0
            },
            "estimated_resolution": {
                "critical": "30 minutes - 2 hours",
                "high": "2-6 hours",
                "medium": "6-12 hours", 
                "low": "1-2 days"
            },
            "requires_specialist": False,
            "cost_factor": 1.1
        },
        {
            "category_id": "general",
            "base_priority": 3,
            "urgency_keywords": {
                "critical": ["ceiling falling", "floor collapse", "major damage"],
                "high": ["door won't close", "window stuck", "cabinet broken"],
                "medium": ["drawer sticking", "paint peeling", "loose handle"],
                "low": ["cosmetic damage", "minor wear", "cleaning needed"]
            },
            "safety_multiplier": 1.2,
            "dependency_factor": 0.8,   # Usually affects one person
            "estimated_resolution": {
                "critical": "1-4 hours",
                "high": "4-12 hours",
                "medium": "1-3 days",
                "low": "3-7 days"
            },
            "requires_specialist": False,
            "cost_factor": 0.8
        }
    ]
    
    # Save categories
    for category in categories:
        doc_ref = db.collection('priority_categories').document(category['category_id'])
        doc_ref.set(category)
        print(f"✅ Enhanced category: {category['category_id']}")
    
    # 2. AI Priority Rules with contextual factors
    priority_rules = [
        {
            "rule_id": "safety_critical",
            "description": "Immediate safety hazards get maximum priority",
            "priority_boost": 10,
            "conditions": {
                "safety_keywords": ["fire", "gas", "electrical shock", "flooding", "emergency"],
                "min_base_priority": 0
            },
            "auto_escalate": True,
            "notification_immediate": True,
            "max_response_time": "30 minutes"
        },
        {
            "rule_id": "multiple_residents",
            "description": "Issues affecting common areas or multiple residents",  
            "priority_boost": 4,
            "conditions": {
                "location_keywords": ["lobby", "elevator", "common", "hallway", "laundry", "parking"],
                "affects_multiple": True
            },
            "multiplier_factor": 1.5,
            "notification_required": True
        },
        {
            "rule_id": "time_sensitive",
            "description": "After-hours and weekend emergencies",
            "priority_boost": 3,
            "conditions": {
                "time_factors": {
                    "after_hours": 1.4,  # 6PM - 8AM
                    "weekend": 1.3,      # Saturday/Sunday  
                    "holiday": 1.2       # Public holidays
                }
            },
            "escalation_delay": "2 hours"
        },
        {
            "rule_id": "resident_vulnerability", 
            "description": "Elderly, disabled, or families with young children",
            "priority_boost": 2,
            "conditions": {
                "resident_tags": ["elderly", "disabled", "family_with_children", "medical_needs"]
            },
            "special_handling": True
        },
        {
            "rule_id": "repeat_issue",
            "description": "Previously reported similar issues get priority",
            "priority_boost": 2,
            "conditions": {
                "similar_tickets_count": 2,  # If 2+ similar tickets exist
                "timeframe_days": 30
            },
            "pattern_recognition": True
        }
    ]
    
    for rule in priority_rules:
        doc_ref = db.collection('priority_rules').document(rule['rule_id'])
        doc_ref.set(rule)
        print(f"✅ Priority rule: {rule['rule_id']}")
    
    # 3. Staff Assignment with skills and workload
    staff_data = [
        {
            "staff_id": "maintenance_001",
            "name": "John Smith",
            "specialties": ["plumbing", "general", "security"],
            "skill_ratings": {
                "plumbing": 4.5,      # Out of 5
                "electrical": 2.0,
                "hvac": 2.5,
                "general": 4.0,
                "security": 3.5
            },
            "current_workload": 0,
            "max_concurrent_tickets": 4,
            "availability": {
                "monday": {"start": "08:00", "end": "17:00"},
                "tuesday": {"start": "08:00", "end": "17:00"},
                "wednesday": {"start": "08:00", "end": "17:00"},
                "thursday": {"start": "08:00", "end": "17:00"},
                "friday": {"start": "08:00", "end": "17:00"},
                "emergency_contact": True
            },
            "avg_resolution_time": 3.2,  # hours
            "success_rate": 0.92,         # 92% first-time fix
            "cost_per_hour": 25.0,
            "location": "Building A",
            "tools_available": ["basic_plumbing", "basic_electrical", "general_tools"]
        },
        {
            "staff_id": "electrical_001", 
            "name": "Sarah Johnson",
            "specialties": ["electrical", "hvac"],
            "skill_ratings": {
                "electrical": 4.8,
                "hvac": 4.2,
                "plumbing": 1.5,
                "general": 3.0,
                "security": 2.0
            },
            "current_workload": 0,
            "max_concurrent_tickets": 3,  # Specialist handles fewer but complex issues
            "availability": {
                "monday": {"start": "07:00", "end": "16:00"},
                "tuesday": {"start": "07:00", "end": "16:00"},
                "wednesday": {"start": "07:00", "end": "16:00"}, 
                "thursday": {"start": "07:00", "end": "16:00"},
                "friday": {"start": "07:00", "end": "16:00"},
                "emergency_contact": True
            },
            "avg_resolution_time": 2.8,
            "success_rate": 0.96,
            "cost_per_hour": 35.0,
            "location": "Building B", 
            "certifications": ["licensed_electrician", "hvac_certified"],
            "tools_available": ["electrical_meter", "hvac_tools", "safety_equipment"]
        }
    ]
    
    for staff in staff_data:
        doc_ref = db.collection('staff_assignments').document(staff['staff_id'])
        doc_ref.set(staff)
        print(f"✅ Staff profile: {staff['name']}")
    
    # 4. AI Training Data for Pattern Recognition
    training_patterns = [
        {
            "pattern_id": "electrical_cascade",
            "description": "Electrical issues often cause secondary problems",
            "trigger_keywords": ["power outage", "circuit breaker"],
            "predicted_followup": ["elevator stopped", "refrigerator not working", "ac not working"],
            "prevention_actions": ["check_all_electrical", "notify_residents"],
            "confidence": 0.85
        },
        {
            "pattern_id": "plumbing_spread",
            "description": "Water leaks can affect multiple units",
            "trigger_keywords": ["pipe leak", "water damage"],
            "predicted_followup": ["ceiling stain", "wall damage", "mold concern"],
            "prevention_actions": ["check_adjacent_units", "moisture_test"],
            "confidence": 0.78
        }
    ]
    
    for pattern in training_patterns:
        doc_ref = db.collection('ai_patterns').document(pattern['pattern_id'])
        doc_ref.set(pattern)
        print(f"✅ AI pattern: {pattern['pattern_id']}")
    
    # 5. Analytics and Learning System
    analytics_structure = {
        "last_updated": datetime.now(),
        "total_tickets_processed": 0,
        "ai_accuracy_rate": 0.0,
        "priority_distribution": {
            "critical": 0,
            "high": 0, 
            "medium": 0,
            "low": 0
        },
        "category_stats": {
            "electrical": {"count": 0, "avg_resolution_time": 0, "satisfaction": 0},
            "plumbing": {"count": 0, "avg_resolution_time": 0, "satisfaction": 0},
            "hvac": {"count": 0, "avg_resolution_time": 0, "satisfaction": 0},
            "security": {"count": 0, "avg_resolution_time": 0, "satisfaction": 0},
            "general": {"count": 0, "avg_resolution_time": 0, "satisfaction": 0}
        },
        "staff_performance": {},
        "learning_feedback": []
    }
    
    doc_ref = db.collection('ai_analytics').document('current')
    doc_ref.set(analytics_structure)
    print("✅ AI analytics structure created")
    
    print("\n🎉 Enhanced AI Priority Database Setup Complete!")
    print("\n📋 Collections Created:")
    print("   - priority_categories (5 detailed categories)")
    print("   - priority_rules (5 contextual rules)")
    print("   - staff_assignments (2 skilled staff)")
    print("   - ai_patterns (2 learning patterns)")
    print("   - ai_analytics (performance tracking)")
    print("\n🤖 Your bot now has advanced AI priority capabilities!")

if __name__ == "__main__":
    setup_enhanced_priority_database()