  1230→        }
  1231→        """
  1232→        frequency_requests_raw = command.get('frequency_requests', [])
  1233→        antenna_id = command.get('antenna_id')
  1234→
  1235→        # Validate input
  1236→        if not frequency_requests_raw or len(frequency_requests_raw) < 2:
  1237→            await self.send_error(websocket, 'INVALID_PARAMS',
  1238→                'Multi-app compromise requires at least 2 frequency requests')
  1239→            return
  1240→
  1241→        # Convert to list of tuples (app_id, frequency)
  1242→        try:
  1243→            frequency_requests = [
  1244→                (req['app_id'], req['frequency'])
  1245→                for req in frequency_requests_raw
  1246→            ]
  1247→        except KeyError as e:
  1248→            await self.send_error(websocket, 'INVALID_PARAMS',
  1249→                f'Missing required field in frequency_requests: {e}')
  1250→            return
  1251→
  1252→        # Calculate compromise
  1253→        result = self.antenna_advisor.calculate_multi_app_telescopic_compromise(
  1254→            frequency_requests, antenna_id
  1255→        )
  1256→
  1257→        if 'error' in result:
  1258→            await self.send_error(websocket, 'CALCULATION_ERROR', result['error'])
  1259→            return
  1260→
  1261→        await websocket.send(json.dumps({
  1262→            'type': 'multi_app_telescopic_compromise',
  1263→            **result,  # Spread all result fields
  1264→            'client_id': client_id
  1265→        }))
  1266→
  1267→    async def send_error(self, websocket, error_code: str, message: str):
  1268→        """
  1269→        Send error message to client
  1270→
  1271→        Args:
  1272→            websocket: Client WebSocket
  1273→            error_code: Error code (e.g., 'INVALID_JSON')
  1274→            message: Human-readable error message
  1275→        """
  1276→        await websocket.send(json.dumps({
  1277→            'type': 'error',
  1278→            'error_code': error_code,
  1279→            'message': message,

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
