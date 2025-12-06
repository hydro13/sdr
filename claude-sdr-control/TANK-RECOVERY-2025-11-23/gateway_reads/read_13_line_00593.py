   407→        elif action == 'update_antenna_inventory':
   408→            await self.handle_update_antenna_inventory(websocket, client_id, command)
   409→
   410→        # TANK HARDWARE PROTECTION: Block ALL TX commands by default
   411→        elif action in ['start_tx', 'stop_tx', 'transmit', 'tx_data', 'send_rf']:
   412→            logger.warning(f"[TX SAFETY] BLOCKED TX command '{action}' from {client_id}")
   413→            await websocket.send(json.dumps({
   414→                'type': 'error',
   415→                'error_code': 'TX_BLOCKED',
   416→                'message': f'TX command blocked for hardware safety',
   417→                'action_blocked': action,
   418→                'reason': 'HackRF TX without antenna = HARDWARE DAMAGE. Use triple-lock unlock flow.',
   419→                'locks_status': self.tx_safety.get_locks_status(),
   420→                'help': 'See documentation for TX unlock procedure (triple-lock system)'
   421→            }))

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
