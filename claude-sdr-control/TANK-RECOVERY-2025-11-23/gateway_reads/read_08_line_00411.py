   900→            'hackrf': hackrf_status
   901→        }
   902→
   903→        await websocket.send(json.dumps(status))
   904→
   905→    async def send_error(self, websocket, error_code: str, message: str):
   906→        """
   907→        Send error message to client
   908→
   909→        Args:
   910→            websocket: Client WebSocket
   911→            error_code: Error code (e.g., 'INVALID_JSON')
   912→            message: Human-readable error message
   913→        """
   914→        await websocket.send(json.dumps({
   915→            'type': 'error',
   916→            'error_code': error_code,
   917→            'message': message,
   918→            'timestamp': datetime.now().isoformat()
   919→        }))
   920→
   921→
   922→async def main():
   923→    """Main entry point"""
   924→    gateway = SDRGateway()
   925→
   926→    try:
   927→        await gateway.start()
   928→    except KeyboardInterrupt:
   929→        logger.info("Shutting down (Ctrl+C)")

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
