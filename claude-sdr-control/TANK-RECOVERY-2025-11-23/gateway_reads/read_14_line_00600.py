  1146→            'client_id': client_id
  1147→        }))
  1148→
  1149→    async def handle_update_antenna_inventory(self, websocket, client_id, command: Dict):
  1150→        """
  1151→        Handle update_antenna_inventory command (user marks antenna as owned)
  1152→
  1153→        Args:
  1154→            websocket: Client WebSocket
  1155→            client_id: Client identifier
  1156→            command: Command with antenna_id, owned, rating, notes
  1157→        """
  1158→        antenna_id = command.get('antenna_id')
  1159→        owned = command.get('owned', False)
  1160→        rating = command.get('rating', None)
  1161→        notes = command.get('notes', None)
  1162→
  1163→        if not antenna_id:
  1164→            await self.send_error(websocket, 'MISSING_ANTENNA_ID', 'antenna_id parameter required')
  1165→            return
  1166→
  1167→        logger.info(f"[ANTENNA ADVISOR] Client {client_id} updating inventory: {antenna_id} (owned={owned})")
  1168→
  1169→        # Update inventory
  1170→        self.antenna_advisor.update_user_inventory(antenna_id, owned, rating, notes)
  1171→
  1172→        await websocket.send(json.dumps({
  1173→            'type': 'antenna_inventory_updated',
  1174→            'antenna_id': antenna_id,
  1175→            'owned': owned,
  1176→            'rating': rating,
  1177→            'notes': notes,
  1178→            'message': f'Antenna inventory updated: {antenna_id}',
  1179→            'client_id': client_id
  1180→        }))

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
