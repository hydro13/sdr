   390→
   391→        elif action == 'get_tx_status':
   392→            await self.handle_get_tx_status(websocket, client_id)
   393→
   394→        elif action == 'get_tx_audit':
   395→            await self.handle_get_tx_audit(websocket, client_id, command)
   396→
   397→        # Streaming-v2: Antenna Advisor commands (intelligent recommendations)
   398→        elif action == 'get_antenna_recommendation':
   399→            await self.handle_get_antenna_recommendation(websocket, client_id, command)
   400→
   401→        elif action == 'get_antenna_list':
   402→            await self.handle_get_antenna_list(websocket, client_id)
   403→
   404→        elif action == 'get_multi_app_recommendations':
   405→            await self.handle_get_multi_app_recommendations(websocket, client_id, command)
   406→
   407→        elif action == 'update_antenna_inventory':
   408→            await self.handle_update_antenna_inventory(websocket, client_id, command)
   409→
   410→        elif action == 'calculate_telescopic_length':
   411→            await self.handle_calculate_telescopic_length(websocket, client_id, command)
   412→
   413→        # TANK HARDWARE PROTECTION: Block ALL TX commands by default
   414→        elif action in ['start_tx', 'stop_tx', 'transmit', 'tx_data', 'send_rf']:
   415→            logger.warning(f"[TX SAFETY] BLOCKED TX command '{action}' from {client_id}")
   416→            await websocket.send(json.dumps({
   417→                'type': 'error',
   418→                'error_code': 'TX_BLOCKED',
   419→                'message': f'TX command blocked for hardware safety',

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
