"""
WebSocket connection manager for real-time communication.

Manages WebSocket connections for chat and notifications between
tutors and students. Supports broadcasting and direct messaging.
"""

from typing import Dict, List
from fastapi import WebSocket
import logging
import json
from datetime import datetime

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages WebSocket connections for real-time features.
    
    Features:
        - Connect/disconnect handling
        - Direct messaging between users
        - Broadcasting to all connected users
        - Connection tracking by user ID
        
    Usage:
        manager = ConnectionManager()
        
        @app.websocket("/ws/{user_id}")
        async def websocket_endpoint(websocket: WebSocket, user_id: int):
            await manager.connect(user_id, websocket)
            try:
                while True:
                    data = await websocket.receive_text()
                    await manager.send_personal_message(data, user_id)
            except WebSocketDisconnect:
                manager.disconnect(user_id)
    """
    
    def __init__(self):
        """
        Initialize connection manager.
        
        active_connections: Dict mapping user_id to WebSocket connection
        """
        self.active_connections: Dict[int, WebSocket] = {}
    
    async def connect(self, user_id: int, websocket: WebSocket):
        """
        Accept and register a new WebSocket connection.
        
        Args:
            user_id: User ID for this connection
            websocket: WebSocket connection object
            
        Note:
            If user already has a connection, it will be replaced.
            This ensures one connection per user.
        """
        await websocket.accept()
        self.active_connections[user_id] = websocket
        logger.info(f"WebSocket connected: user_id={user_id}")
        
        # Send welcome message
        await self.send_personal_message(
            {
                "type": "connection",
                "message": "Connected to TutorHub",
                "timestamp": datetime.utcnow().isoformat()
            },
            user_id
        )
    
    def disconnect(self, user_id: int):
        """
        Remove a WebSocket connection.
        
        Args:
            user_id: User ID to disconnect
            
        Note:
            Called when connection is closed or lost.
        """
        if user_id in self.active_connections:
            del self.active_connections[user_id]
            logger.info(f"WebSocket disconnected: user_id={user_id}")
    
    async def send_personal_message(self, message: dict, user_id: int):
        """
        Send a message to a specific user.
        
        Args:
            message: Message data (dict will be JSON serialized)
            user_id: Target user ID
            
        Example:
            await manager.send_personal_message(
                {"type": "notification", "text": "New lesson scheduled"},
                user_id=1
            )
            
        Note:
            If user is not connected, message is silently dropped.
            In production, consider queuing messages for offline users.
        """
        if user_id in self.active_connections:
            websocket = self.active_connections[user_id]
            try:
                await websocket.send_json(message)
                logger.debug(f"Message sent to user_id={user_id}")
            except Exception as e:
                logger.error(f"Error sending message to user_id={user_id}: {e}")
                self.disconnect(user_id)
    
    async def broadcast(self, message: dict, exclude_user: int = None):
        """
        Broadcast a message to all connected users.
        
        Args:
            message: Message data to broadcast
            exclude_user: Optional user ID to exclude from broadcast
            
        Example:
            await manager.broadcast(
                {"type": "announcement", "text": "System maintenance in 10 minutes"},
                exclude_user=1  # Don't send to user who triggered it
            )
            
        Note:
            Useful for system announcements or group notifications.
        """
        disconnected_users = []
        
        for user_id, websocket in self.active_connections.items():
            if exclude_user and user_id == exclude_user:
                continue
            
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"Error broadcasting to user_id={user_id}: {e}")
                disconnected_users.append(user_id)
        
        # Clean up disconnected users
        for user_id in disconnected_users:
            self.disconnect(user_id)
        
        logger.info(f"Broadcast sent to {len(self.active_connections)} users")
    
    async def send_lesson_notification(
        self,
        user_id: int,
        lesson_data: dict
    ):
        """
        Send a lesson notification to a user.
        
        Args:
            user_id: User ID to notify
            lesson_data: Lesson information
            
        Example:
            await manager.send_lesson_notification(
                user_id=1,
                lesson_data={
                    "id": 123,
                    "topic": "Math",
                    "date": "2024-01-15T10:00:00",
                    "student_name": "John Doe"
                }
            )
            
        Note:
            Specialized notification for new/updated lessons.
            Can be extended to include reminders, cancellations, etc.
        """
        message = {
            "type": "lesson_notification",
            "action": "created",
            "lesson": lesson_data,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        await self.send_personal_message(message, user_id)
    
    async def send_chat_message(
        self,
        from_user_id: int,
        to_user_id: int,
        message_text: str
    ):
        """
        Send a chat message between users.
        
        Args:
            from_user_id: Sender user ID
            to_user_id: Recipient user ID
            message_text: Message content
            
        Example:
            await manager.send_chat_message(
                from_user_id=1,
                to_user_id=2,
                message_text="Hello! When is our next lesson?"
            )
            
        Note:
            In production, store messages in database for history.
            This implementation only handles real-time delivery.
        """
        message = {
            "type": "chat",
            "from_user_id": from_user_id,
            "message": message_text,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Send to recipient
        await self.send_personal_message(message, to_user_id)
        
        # Echo back to sender for confirmation
        message["sent"] = True
        await self.send_personal_message(message, from_user_id)
    
    def get_connected_users(self) -> List[int]:
        """
        Get list of currently connected user IDs.
        
        Returns:
            List[int]: List of connected user IDs
            
        Example:
            >>> manager.get_connected_users()
            [1, 5, 12, 23]
        """
        return list(self.active_connections.keys())
    
    def is_user_connected(self, user_id: int) -> bool:
        """
        Check if a user is currently connected.
        
        Args:
            user_id: User ID to check
            
        Returns:
            bool: True if user is connected, False otherwise
            
        Example:
            >>> manager.is_user_connected(1)
            True
        """
        return user_id in self.active_connections


# Global connection manager instance
manager = ConnectionManager()
