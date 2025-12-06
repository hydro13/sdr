  1200→        # Calculate optimal length
  1201→        result = self.antenna_advisor.calculate_telescopic_length(frequency, antenna_id)
  1202→
  1203→        if 'error' in result:
  1204→            await self.send_error(websocket, 'CALCULATION_ERROR', result['error'])
  1205→            return
  1206→
  1207→        await websocket.send(json.dumps({
  1208→            'type': 'telescopic_length_calculated',
  1209→            **result,  # Spread all result fields
  1210→            'client_id': client_id
  1211→        }))
  1212→
  1213→    async def send_error(self, websocket, error_code: str, message: str):
  1214→        """
  1215→        Send error message to client
  1216→
  1217→        Args:
  1218→            websocket: Client WebSocket
  1219→            error_code: Error code (e.g., 'INVALID_JSON')
  1220→            message: Human-readable error message
  1221→        """
  1222→        await websocket.send(json.dumps({
  1223→            'type': 'error',
  1224→            'error_code': error_code,
  1225→            'message': message,
  1226→            'timestamp': datetime.now().isoformat()
  1227→        }))
  1228→
  1229→
  1230→async def main():
  1231→    """Main entry point"""
  1232→    gateway = SDRGateway()
  1233→
  1234→    try:
  1235→        await gateway.start()
  1236→    except KeyboardInterrupt:
  1237→        logger.info("Shutting down (Ctrl+C)")
  1238→    except Exception as e:
  1239→        logger.error(f"Fatal error: {e}")
  1240→
  1241→        # Phase 5: Log fatal error
  1242→        import traceback
  1243→        db_logger.log_error(
  1244→            error_type=type(e).__name__,
  1245→            message=str(e),
  1246→            traceback=traceback.format_exc()
  1247→        )
  1248→        raise
  1249→    finally:

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
