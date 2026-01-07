"""
WebSocket API endpoint for real-time communication.

Handles WebSocket connections for chat and notifications.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from app.core.websocket import manager
from app.core.security import decode_token
import logging
import json

logger = logging.getLogger(__name__)

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/{user_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    user_id: int,
    token: str = Query(..., description="JWT access token")
):
    """
    WebSocket endpoint for real-time communication.
    
    **Authentication:**
    - Requires JWT token as query parameter
    - Token is validated before accepting connection
    
    **Message Types:**
    - chat: Direct messages between users
    - lesson_notification: New/updated lesson alerts
    - connection: Connection status messages
    
    **Usage:**
    ```javascript
    const ws = new WebSocket('ws://localhost:8000/api/ws/1?token=YOUR_JWT_TOKEN');
    
    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        console.log('Received:', data);
    };
    
    // Send chat message
    ws.send(JSON.stringify({
        type: 'chat',
        to_user_id: 2,
        message: 'Hello!'
    }));
    ```
    
    **Connection Management:**
    - One connection per user
    - Automatic reconnection on disconnect
    - Connection status tracked in manager
    """
    
    # Validate token
    try:
        token_data = decode_token(token)
        
        # Verify user_id matches token
        if token_data.user_id != user_id:
            await websocket.close(code=1008, reason="Unauthorized")
            return
            
    except Exception as e:
        logger.error(f"WebSocket auth failed: {e}")
        await websocket.close(code=1008, reason="Invalid token")
        return
    
    # Accept connection
    await manager.connect(user_id, websocket)
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            
            try:
                message = json.loads(data)
                message_type = message.get("type")
                
                # Handle different message types
                if message_type == "chat":
                    # Send chat message to another user
                    to_user_id = message.get("to_user_id")
                    message_text = message.get("message")
                    
                    if to_user_id and message_text:
                        await manager.send_chat_message(
                            from_user_id=user_id,
                            to_user_id=to_user_id,
                            message_text=message_text
                        )
                
                elif message_type == "ping":
                    # Respond to ping for connection health check
                    await manager.send_personal_message(
                        {"type": "pong"},
                        user_id
                    )
                
                else:
                    # Echo unknown messages
                    await manager.send_personal_message(
                        {"type": "error", "message": "Unknown message type"},
                        user_id
                    )
                    
            except json.JSONDecodeError:
                logger.error(f"Invalid JSON from user {user_id}")
                await manager.send_personal_message(
                    {"type": "error", "message": "Invalid JSON"},
                    user_id
                )
                
    except WebSocketDisconnect:
        manager.disconnect(user_id)
        logger.info(f"User {user_id} disconnected")
