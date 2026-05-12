# enhanced_priority_methods.py
# Add these methods to your HomeHiveBuddy class

import re
import json
from datetime import datetime, time
from typing import Dict, List, Tuple, Optional
import google.generativeai as genai

class EnhancedPrioritySystem:
    """Add these methods to your HomeHiveBuddy class"""
    
    async def calculate_ai_priority(self, description: str, user_context: dict = None) -> dict:
        """
        Advanced AI-powered priority calculation
        Returns comprehensive priority analysis
        """
        try:
            # Step 1: Get AI analysis from Gemini
            ai_analysis = await self.get_gemini_priority_analysis(description)
            
            # Step 2: Apply contextual factors
            contextual_score = await self.apply_contextual_factors(description, user_context)
            
            # Step 3: Check historical patterns
            pattern_boost = await self.check_historical_patterns(description)
            
            # Step 4: Calculate final priority
            final_priority = await self.calculate_final_priority(
                ai_analysis, contextual_score, pattern_boost
            )
            
            return final_priority
            
        except Exception as e:
            logger.error(f"AI priority calculation failed: {e}")
            return self.fallback_priority_calculation(description)
    
    async def get_gemini_priority_analysis(self, description: str) -> dict:
        """Use Gemini AI for intelligent issue analysis"""
        
        prompt = f"""
        Analyze this maintenance request and provide a detailed assessment:
        
        REQUEST: "{description}"
        
        Please analyze and respond in JSON format with:
        {{
            "category": "electrical|plumbing|hvac|security|general",
            "urgency_level": "critical|high|medium|low",
            "safety_risk": 0-10,
            "complexity": 1-5,
            "estimated_time": "time in hours",
            "requires_specialist": true/false,
            "potential_escalation": "description of what could happen if delayed",
            "similar_keywords": ["list", "of", "related", "terms"],
            "confidence": 0-1,
            "reasoning": "brief explanation of the analysis"
        }}
        
        Consider:
        - Safety implications (fire, water damage, electrical hazards)
        - Impact on multiple residents vs single unit
        - Urgency based on time sensitivity
        - Required expertise level
        - Potential for issue to worsen
        """
        
        try:
            response = await self.gemini_model.generate_content_async(prompt)
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response.text, re.DOTALL)
            if json_match:
                ai_result = json.loads(json_match.group())
                return ai_result
            else:
                raise ValueError("No JSON found in AI response")
                
        except Exception as e:
            logger.error(f"Gemini analysis failed: {e}")
            return self.fallback_ai_analysis(description)
    
    async def apply_contextual_factors(self, description: str, user_context: dict = None) -> dict:
        """Apply time, location, and user-specific factors"""
        
        factors = {
            "time_factor": 1.0,
            "location_factor": 1.0, 
            "resident_factor": 1.0,
            "seasonal_factor": 1.0
        }
        
        current_time = datetime.now()
        current_hour = current_time.hour
        
        # Time-based factors
        if current_hour < 8 or current_hour > 18:  # After hours
            factors["time_factor"] = 1.3
        if current_time.weekday() >= 5:  # Weekend
            factors["time_factor"] *= 1.2
            
        # Location-based factors (common areas get priority)
        location_keywords = {
            "lobby": 1.8, "elevator": 2.0, "parking": 1.6, "laundry": 1.4,
            "common": 1.5, "hallway": 1.3, "gym": 1.2, "roof": 1.4
        }
        
        description_lower = description.lower()
        for location, multiplier in location_keywords.items():
            if location in description_lower:
                factors["location_factor"] = max(factors["location_factor"], multiplier)
        
        # Seasonal factors for HVAC
        month = current_time.month
        if "heating" in description_lower and month in [12, 1, 2]:  # Winter heating
            factors["seasonal_factor"] = 1.8
        elif "cooling" in description_lower and month in [6, 7, 8]:  # Summer cooling  
            factors["seasonal_factor"] = 1.6
            
        # User-specific factors (if available)
        if user_context:
            if user_context.get("vulnerable_resident"):  # Elderly, disabled, etc.
                factors["resident_factor"] = 1.4
            if user_context.get("previous_issues", 0) >= 3:  # Frequent reporter
                factors["resident_factor"] *= 1.2
                
        return factors
    
    async def check_historical_patterns(self, description: str) -> float:
        """Check for patterns that indicate cascading issues"""
        
        try:
            # Get recent similar tickets (last 30 days)
            thirty_days_ago = datetime.now() - timedelta(days=30)
            
            recent_tickets = self.db.collection('tickets')\
                                  .where('created_at', '>', thirty_days_ago)\
                                  .stream()
            
            similar_count = 0
            escalation_pattern = False
            
            for ticket_doc in recent_tickets:
                ticket_data = ticket_doc.to_dict()
                ticket_desc = ticket_data.get('description', '').lower()
                
                # Check for similar keywords
                if self.calculate_similarity(description.lower(), ticket_desc) > 0.6:
                    similar_count += 1
                    
                    # Check if previous similar tickets escalated
                    if ticket_data.get('escalated', False):
                        escalation_pattern = True
            
            # Calculate pattern boost
            pattern_boost = 0.0
            if similar_count >= 2:
                pattern_boost += 0.3  # Multiple similar issues
            if escalation_pattern:
                pattern_boost += 0.5  # Previous escalations
                
            return min(pattern_boost, 1.0)  # Cap at 1.0
            
        except Exception as e:
            logger.error(f"Pattern analysis failed: {e}")
            return 0.0
    
    def calculate_similarity(self, text1: str, text2: str) -> float:
        """Simple text similarity calculation"""
        words1 = set(text1.split())
        words2 = set(text2.split())
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    async def calculate_final_priority(self, ai_analysis: dict, contextual_factors: dict, pattern_boost: float) -> dict:
        """Combine all factors into final priority score"""
        
        # Base priority from AI analysis
        urgency_scores = {"critical": 10, "high": 7, "medium": 4, "low": 2}
        base_score = urgency_scores.get(ai_analysis.get('urgency_level', 'medium'), 4)
        
        # Safety multiplier
        safety_risk = ai_analysis.get('safety_risk', 5)
        safety_multiplier = 1.0 + (safety_risk / 10.0)  # 1.0 to 2.0
        
        # Apply contextual factors
        context_multiplier = (
            contextual_factors['time_factor'] * 
            contextual_factors['location_factor'] *
            contextual_factors['resident_factor'] *
            contextual_factors['seasonal_factor']
        )
        
        # Calculate final score
        final_score = base_score * safety_multiplier * context_multiplier + pattern_boost
        
        # Determine priority level and response time
        if final_score >= 8.5:
            priority_level = "P0"  # Critical - Immediate
            response_time = "30 minutes"
            escalate_immediately = True
        elif final_score >= 6.5:
            priority_level = "P1"  # High - 2 hours
            response_time = "2 hours" 
            escalate_immediately = False
        elif final_score >= 4.0:
            priority_level = "P2"  # Medium - 6 hours
            response_time = "6 hours"
            escalate_immediately = False
        else:
            priority_level = "P3"  # Low - 24 hours
            response_time = "24 hours"
            escalate_immediately = False
        
        return {
            "priority_level": priority_level,
            "priority_score": round(final_score, 2),
            "category": ai_analysis.get('category', 'general'),
            "urgency_level": ai_analysis.get('urgency_level', 'medium'),
            "safety_risk": ai_analysis.get('safety_risk', 5),
            "requires_specialist": ai_analysis.get('requires_specialist', False),
            "estimated_time": ai_analysis.get('estimated_time', '4 hours'),
            "response_time": response_time,
            "escalate_immediately": escalate_immediately,
            "reasoning": ai_analysis.get('reasoning', 'Standard prioritization'),
            "contextual_factors": contextual_factors,
            "pattern_boost": pattern_boost,
            "confidence": ai_analysis.get('confidence', 0.7)
        }
    
    def fallback_priority_calculation(self, description: str) -> dict:
        """Fallback method when AI analysis fails"""
        description_lower = description.lower()
        
        # Critical keywords
        critical_keywords = ['fire', 'gas', 'flood', 'emergency', 'danger', 'sparking']
        high_keywords = ['leak', 'broken', 'not working', 'blocked']
        
        if any(keyword in description_lower for keyword in critical_keywords):
            priority_level = "P0"
            response_time = "30 minutes"
        elif any(keyword in description_lower for keyword in high_keywords):
            priority_level = "P1" 
            response_time = "2 hours"
        else:
            priority_level = "P2"
            response_time = "6 hours"
            
        return {
            "priority_level": priority_level,
            "priority_score": 5.0,
            "category": "general",
            "response_time": response_time,
            "escalate_immediately": priority_level == "P0",
            "reasoning": "Fallback keyword-based analysis",
            "confidence": 0.5
        }
    
    def fallback_ai_analysis(self, description: str) -> dict:
        """Fallback AI analysis when Gemini fails"""
        return {
            "category": "general",
            "urgency_level": "medium", 
            "safety_risk": 3,
            "complexity": 3,
            "estimated_time": "4 hours",
            "requires_specialist": False,
            "confidence": 0.3,
            "reasoning": "Fallback analysis - AI unavailable"
        }
    
    async def assign_optimal_staff(self, priority_data: dict, location: str = None) -> dict:
        """AI-powered staff assignment based on skills, workload, and availability"""
        
        try:
            # Get all available staff
            staff_docs = self.db.collection('staff_assignments').stream()
            available_staff = []
            
            current_time = datetime.now()
            current_day = current_time.strftime('%A').lower()
            current_hour = current_time.hour
            
            for staff_doc in staff_docs:
                staff_data = staff_doc.to_dict()
                
                # Check availability
                if current_day in staff_data.get('availability', {}):
                    schedule = staff_data['availability'][current_day]
                    start_hour = int(schedule.get('start', '09:00').split(':')[0])
                    end_hour = int(schedule.get('end', '17:00').split(':')[0])
                    
                    # Check if currently available or emergency contact
                    if (start_hour <= current_hour <= end_hour) or staff_data.get('emergency_contact', False):
                        # Check workload capacity
                        if staff_data.get('current_workload', 0) < staff_data.get('max_concurrent_tickets', 5):
                            available_staff.append(staff_data)
            
            if not available_staff:
                return {"assigned_staff": None, "reason": "No staff available"}
            
            # Calculate best match
            category = priority_data.get('category', 'general')
            requires_specialist = priority_data.get('requires_specialist', False)
            
            best_staff = None
            best_score = 0
            
            for staff in available_staff:
                score = 0
                
                # Skill match (40% of score)
                skill_rating = staff.get('skill_ratings', {}).get(category, 1.0)
                score += skill_rating * 0.4
                
                # Availability factor (30% of score)  
                workload_factor = 1 - (staff.get('current_workload', 0) / staff.get('max_concurrent_tickets', 5))
                score += workload_factor * 0.3
                
                # Success rate (20% of score)
                score += staff.get('success_rate', 0.8) * 0.2
                
                # Response time factor (10% of score)
                avg_time = staff.get('avg_resolution_time', 4.0)
                time_factor = max(0, (6.0 - avg_time) / 6.0)  # Better score for faster resolution
                score += time_factor * 0.1
                
                # Bonus for specialists when needed
                if requires_specialist and category in staff.get('specialties', []):
                    score += 0.5
                    
                if score > best_score:
                    best_score = score
                    best_staff = staff
            
            if best_staff:
                # Update staff workload
                staff_ref = self.db.collection('staff_assignments').document(best_staff['staff_id'])
                staff_ref.update({
                    'current_workload': firestore.Increment(1),
                    'last_assigned': datetime.now()
                })
                
                return {
                    "assigned_staff": best_staff,
                    "match_score": round(best_score, 2),
                    "assignment_reason": f"Best match for {category} with {best_score:.1f} compatibility score"
                }
            else:
                return {"assigned_staff": None, "reason": "No suitable staff found"}
                
        except Exception as e:
            logger.error(f"Staff assignment failed: {e}")
            return {"assigned_staff": None, "reason": f"Assignment error: {str(e)}"}
    
    async def enhanced_handle_maintenance_request(self, update: Update, text: str, is_voice: bool = False):
        """Enhanced maintenance request handler with AI priority system"""
        
        user_id = update.effective_user.id
        username = update.effective_user.username or update.effective_user.first_name
        
        # Generate ticket number  
        ticket_id = f"T{self.ticket_counter}"
        self.ticket_counter += 1
        
        # Get user context for better prioritization
        user_context = await self.get_user_context(user_id)
        
        # AI-powered priority calculation
        await update.message.reply_text("🤖 Analyzing your request with AI...")
        
        priority_analysis = await self.calculate_ai_priority(text, user_context)
        
        # Extract location
        room_match = re.search(r'room\s*(\d+)', text, re.IGNORECASE)
        location = f"Room {room_match.group(1)}" if room_match else "Not specified"
        
        # Find optimal staff assignment
        staff_assignment = await self.assign_optimal_staff(priority_analysis, location)
        
        # Create enhanced ticket with AI data
        ticket_data = {
            'ticket_id': ticket_id,
            'user_id': user_id,
            'username': username,
            'description': text,
            'location': location,
            'priority_level': priority_analysis['priority_level'],
            'priority_score': priority_analysis['priority_score'],
            'category': priority_analysis['category'],
            'safety_risk': priority_analysis['safety_risk'],
            'requires_specialist': priority_analysis['requires_specialist'],
            'estimated_time': priority_analysis['estimated_time'],
            'response_time': priority_analysis['response_time'],
            'ai_reasoning': priority_analysis['reasoning'],
            'ai_confidence': priority_analysis['confidence'],
            'contextual_factors': priority_analysis['contextual_factors'],
            'assigned_staff': staff_assignment.get('assigned_staff', {}).get('staff_id'),
            'staff_name': staff_assignment.get('assigned_staff', {}).get('name'),
            'assignment_reason': staff_assignment.get('assignment_reason'),
            'status': 'Open',
            'created_at': datetime.now(),
            'escalate_immediately': priority_analysis['escalate_immediately'],
            'is_voice_request': is_voice
        }
        
        # Save enhanced ticket
        await self.save_enhanced_ticket(ticket_data)
        
        # Create detailed response
        priority_emoji = {
            "P0": "🚨", "P1": "⚡", "P2": "⏰", "P3": "📝"
        }
        
        safety_warning = ""
        if priority_analysis['safety_risk'] >= 7:
            safety_warning = f"\n⚠️ **SAFETY ALERT**: Risk Level {priority_analysis['safety_risk']}/10"
        
        staff_info = ""
        if staff_assignment.get('assigned_staff'):
            staff = staff_assignment['assigned_staff']
            staff_info = f"\n👨‍🔧 **Assigned to**: {staff['name']} ({staff.get('specialties', ['General'])[0].title()} Specialist)"
        
        response_text = f"""
{priority_emoji.get(priority_analysis['priority_level'], '📝')} **Ticket {ticket_id} Created!**

📋 **Issue**: {text}
📍 **Location**: {location}
🏷️ **Category**: {priority_analysis['category'].title()}
🚨 **Priority**: {priority_analysis['priority_level']} (Score: {priority_analysis['priority_score']})
⏱️ **Response Time**: {priority_analysis['response_time']}
{safety_warning}{staff_info}

🤖 **AI Analysis**: {priority_analysis['reasoning']}
📊 **Confidence**: {priority_analysis['confidence']*100:.0f}%

{self.get_enhanced_eta_message(priority_analysis)}
        """
        
        # Create action buttons
        keyboard = [
            [InlineKeyboardButton("📊 Check Status", callback_data=f"status_{ticket_id}")],
            [InlineKeyboardButton("🔄 Update Issue", callback_data=f"update_{ticket_id}")],
            [InlineKeyboardButton("❌ Cancel Ticket", callback_data=f"cancel_{ticket_id}")]
        ]
        
        # Add escalation button for high priority
        if priority_analysis['priority_level'] in ['P0', 'P1']:
            keyboard.append([InlineKeyboardButton("📞 Call Emergency", callback_data=f"emergency_{ticket_id}")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Send voice response if original was voice
        if is_voice:
            voice_response = f"Ticket {ticket_id} created with {priority_analysis['priority_level']} priority. {priority_analysis['response_time']} response time."
            voice_bytes = await self.text_to_voice(voice_response)
            if voice_bytes:
                await update.message.reply_voice(voice=voice_bytes)
        
        await update.message.reply_text(response_text, parse_mode='Markdown', reply_markup=reply_markup)
        
        # Handle immediate escalation
        if priority_analysis['escalate_immediately']:
            await self.immediate_escalation(ticket_data)
        
        # Notify assigned staff
        if staff_assignment.get('assigned_staff'):
            await self.notify_assigned_staff(ticket_data, staff_assignment['assigned_staff'])
        
        # Update analytics
        await self.update_ai_analytics(priority_analysis, ticket_data)
    
    async def get_user_context(self, user_id: int) -> dict:
        """Get user context for better prioritization"""
        try:
            user_doc = self.db.collection('users').document(str(user_id)).get()
            if user_doc.exists:
                user_data = user_doc.to_dict()
                
                # Count previous issues
                tickets = self.db.collection('tickets')\
                             .where('user_id', '==', user_id)\
                             .stream()
                previous_issues = len(list(tickets))
                
                return {
                    "previous_issues": previous_issues,
                    "vulnerable_resident": user_data.get('vulnerable_resident', False),
                    "preferred_contact": user_data.get('preferred_contact', 'telegram'),
                    "location": user_data.get('room_number', 'unknown')
                }
            return {}
        except Exception as e:
            logger.error(f"Failed to get user context: {e}")
            return {}
    
    def get_enhanced_eta_message(self, priority_analysis: dict) -> str:
        """Get enhanced ETA message with AI insights"""
        priority_level = priority_analysis['priority_level']
        
        if priority_level == "P0":
            return "🚨 **CRITICAL**: Maintenance team alerted immediately! Stay safe and evacuate if necessary."
        elif priority_level == "P1":
            return "⚡ **HIGH PRIORITY**: Specialist dispatched. You'll receive updates every hour."
        elif priority_level == "P2":
            return "⏰ **STANDARD**: Your request is queued. Updates available on /status"
        else:
            return "📝 **LOW PRIORITY**: Scheduled for next available slot. No immediate action required."
    
    async def save_enhanced_ticket(self, ticket_data: dict):
        """Save enhanced ticket with full AI analysis"""
        doc_ref = self.db.collection('tickets').document(ticket_data['ticket_id'])
        doc_ref.set(ticket_data)
        
        # Also save in priority queue for staff dashboard
        priority_queue_data = {
            'ticket_id': ticket_data['ticket_id'],
            'priority_score': ticket_data['priority_score'],
            'priority_level': ticket_data['priority_level'],
            'category': ticket_data['category'],
            'created_at': ticket_data['created_at'],
            'assigned_staff': ticket_data.get('assigned_staff'),
            'status': 'Open'
        }
        
        queue_ref = self.db.collection('priority_queue').document(ticket_data['ticket_id'])
        queue_ref.set(priority_queue_data)
    
    async def immediate_escalation(self, ticket_data: dict):
        """Handle immediate escalation for critical issues"""
        escalation_data = {
            'ticket_id': ticket_data['ticket_id'],
            'escalated_at': datetime.now(),
            'escalation_reason': 'AI_CRITICAL_PRIORITY',
            'original_priority': ticket_data['priority_level'],
            'safety_risk': ticket_data['safety_risk'],
            'notified_channels': []
        }
        
        # Save escalation record
        escalation_ref = self.db.collection('escalations').document(ticket_data['ticket_id'])
        escalation_ref.set(escalation_data)
        
        # Send emergency notifications
        management_chat_id = os.getenv('MANAGEMENT_CHAT_ID')
        if management_chat_id:
            emergency_msg = f"""
🚨 **CRITICAL MAINTENANCE EMERGENCY** 🚨

**Ticket**: {ticket_data['ticket_id']}
**Issue**: {ticket_data['description']}
**Location**: {ticket_data['location']}
**Safety Risk**: {ticket_data['safety_risk']}/10
**Assigned**: {ticket_data.get('staff_name', 'Unassigned')}

**AI Reasoning**: {ticket_data['ai_reasoning']}

⚠️ IMMEDIATE ATTENTION REQUIRED ⚠️
            """
            try:
                await self.application.bot.send_message(
                    chat_id=management_chat_id, 
                    text=emergency_msg, 
                    parse_mode='Markdown'
                )
            except Exception as e:
                logger.error(f"Failed to send emergency notification: {e}")
    
    async def notify_assigned_staff(self, ticket_data: dict, staff_data: dict):
        """Notify assigned staff member"""
        # In a real system, you'd send SMS, email, or push notification
        logger.info(f"Notifying {staff_data['name']} about ticket {ticket_data['ticket_id']}")
        
        # Update staff record with assignment
        staff_ref = self.db.collection('staff_assignments').document(staff_data['staff_id'])
        staff_ref.update({
            'current_assignments': firestore.ArrayUnion([ticket_data['ticket_id']]),
            'last_notification': datetime.now()
        })
    
    async def update_ai_analytics(self, priority_analysis: dict, ticket_data: dict):
        """Update AI analytics for continuous learning"""
        try:
            analytics_ref = self.db.collection('ai_analytics').document('current')
            
            # Increment counters
            analytics_ref.update({
                'total_tickets_processed': firestore.Increment(1),
                f'priority_distribution.{priority_analysis["priority_level"]}': firestore.Increment(1),
                f'category_stats.{priority_analysis["category"]}.count': firestore.Increment(1),
                'last_updated': datetime.now()
            })
            
            # Store prediction for later accuracy analysis
            prediction_data = {
                'ticket_id': ticket_data['ticket_id'],
                'predicted_priority': priority_analysis['priority_level'],
                'predicted_category': priority_analysis['category'],
                'confidence': priority_analysis['confidence'],
                'timestamp': datetime.now(),
                'actual_priority': None,  # To be updated later
                'actual_resolution_time': None  # To be updated when resolved
            }
            
            prediction_ref = self.db.collection('ai_predictions').document(ticket_data['ticket_id'])
            prediction_ref.set(prediction_data)
            
        except Exception as e:
            logger.error(f"Failed to update analytics: {e}")
    
    async def learn_from_feedback(self, ticket_id: str, actual_priority: str, resolution_time: float, satisfaction: int):
        """Update AI model based on actual outcomes"""
        try:
            # Update prediction record with actual results
            prediction_ref = self.db.collection('ai_predictions').document(ticket_id)
            prediction_ref.update({
                'actual_priority': actual_priority,
                'actual_resolution_time': resolution_time,
                'resident_satisfaction': satisfaction,
                'feedback_received': datetime.now()
            })
            
            # Calculate accuracy
            prediction_doc = prediction_ref.get()
            if prediction_doc.exists:
                prediction_data = prediction_doc.to_dict()
                predicted = prediction_data['predicted_priority']
                actual = actual_priority
                
                # Simple accuracy calculation
                accuracy = 1.0 if predicted == actual else 0.5 if abs(ord(predicted[1]) - ord(actual[1])) == 1 else 0.0
                
                # Update overall analytics
                analytics_ref = self.db.collection('ai_analytics').document('current')
                analytics_ref.update({
                    'learning_feedback': firestore.ArrayUnion([{
                        'ticket_id': ticket_id,
                        'accuracy': accuracy,
                        'timestamp': datetime.now()
                    }])
                })
                
        except Exception as e:
            logger.error(f"Failed to process learning feedback: {e}")
    
    async def get_priority_dashboard_data(self) -> dict:
        """Get data for priority dashboard"""
        try:
            # Get current open tickets
            open_tickets = self.db.collection('priority_queue')\
                              .where('status', '==', 'Open')\
                              .order_by('priority_score', direction=firestore.Query.DESCENDING)\
                              .limit(20)\
                              .stream()
            
            tickets_data = []
            priority_counts = {"P0": 0, "P1": 0, "P2": 0, "P3": 0}
            
            for ticket_doc in open_tickets:
                ticket_data = ticket_doc.to_dict()
                tickets_data.append(ticket_data)
                priority_counts[ticket_data['priority_level']] += 1
            
            # Get analytics
            analytics_doc = self.db.collection('ai_analytics').document('current').get()
            analytics_data = analytics_doc.to_dict() if analytics_doc.exists else {}
            
            return {
                'open_tickets': tickets_data,
                'priority_counts': priority_counts,
                'analytics': analytics_data,
                'last_updated': datetime.now()
            }
            
        except Exception as e:
            logger.error(f"Failed to get dashboard data: {e}")
            return {'error': str(e)}