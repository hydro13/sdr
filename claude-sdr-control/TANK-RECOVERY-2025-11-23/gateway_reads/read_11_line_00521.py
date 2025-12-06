   351→    async def process_command(self, websocket, client_id, command: Dict):
   352→        """
   353→        Process client command
   354→
   355→        Args:
   356→            websocket: Client WebSocket
   357→            client_id: Client identifier
   358→            command: Parsed JSON command
   359→        """
   360→        action = command.get('action')
   361→
   362→        # Phase 5.1: Streaming mode commands (NEW)
   363→        if action == 'start_stream':
   364→            await self.handle_start_stream(websocket, client_id, command)
   365→
   366→        elif action == 'stop_stream':
   367→            await self.handle_stop_stream(websocket, client_id)
   368→
   369→        elif action == 'change_frequency':
   370→            await self.handle_change_frequency(websocket, client_id, command)
   371→
   372→        # Streaming-v2: TX Safety commands (TANK hardware protection)
   373→        elif action == 'unlock_admin':
   374→            await self.handle_unlock_admin(websocket, client_id, command)
   375→
   376→        elif action == 'lock_admin':
   377→            await self.handle_lock_admin(websocket, client_id, command)
   378→
   379→        elif action == 'confirm_antenna':
   380→            await self.handle_confirm_antenna(websocket, client_id, command)
   381→
   382→        elif action == 'revoke_antenna':
   383→            await self.handle_revoke_antenna(websocket, client_id, command)
   384→
   385→        elif action == 'get_tx_status':
   386→            await self.handle_get_tx_status(websocket, client_id)
   387→
   388→        elif action == 'get_tx_audit':
   389→            await self.handle_get_tx_audit(websocket, client_id, command)
   390→
   391→        # TANK HARDWARE PROTECTION: Block ALL TX commands by default
   392→        elif action in ['start_tx', 'stop_tx', 'transmit', 'tx_data', 'send_rf']:
   393→            logger.warning(f"[TX SAFETY] BLOCKED TX command '{action}' from {client_id}")
   394→            await websocket.send(json.dumps({
   395→                'type': 'error',
   396→                'error_code': 'TX_BLOCKED',
   397→                'message': f'TX command blocked for hardware safety',
   398→                'action_blocked': action,
   399→                'reason': 'HackRF TX without antenna = HARDWARE DAMAGE. Use triple-lock unlock flow.',
   400→                'locks_status': self.tx_safety.get_locks_status(),
   401→                'help': 'See documentation for TX unlock procedure (triple-lock system)'
   402→            }))
   403→
   404→        # Existing Phase 2-4 commands (backward compatible)
   405→        elif action == 'request_frequency':
   406→            await self.handle_request_frequency(websocket, client_id, command)
   407→
   408→        elif action == 'stop':
   409→            await self.handle_stop(websocket, client_id)
   410→
   411→        elif action == 'get_status':
   412→            await self.handle_get_status(websocket, client_id)
   413→
   414→        else:
   415→            await self.send_error(
   416→                websocket,
   417→                'UNKNOWN_ACTION',
   418→                f"Unknown action: {action}"
   419→            )
   420→
   421→    async def handle_request_frequency(self, websocket, client_id, command: Dict):
   422→        """
   423→        Handle frequency request command (Phase 4 - Smart Scheduling)
   424→
   425→        Args:
   426→            websocket: Client WebSocket
   427→            client_id: Client identifier
   428→            command: Command with frequency, sample_rate, gains
   429→        """
   430→        # Extract parameters
   431→        frequency = command.get('frequency')
   432→        sample_rate = command.get('sample_rate', 2_000_000)  # Default 2 MSPS
   433→        lna_gain = command.get('lna_gain', 32)
   434→        vga_gain = command.get('vga_gain', 40)
   435→        priority = command.get('priority', 0)
   436→
   437→        # Validate
   438→        if not frequency:
   439→            await self.send_error(websocket, 'MISSING_FREQUENCY', 'frequency parameter required')
   440→            return
   441→
   442→        if frequency < 1e6 or frequency > 6e9:
   443→            await self.send_error(websocket, 'INVALID_FREQUENCY', 'Frequency must be 1 MHz - 6 GHz')
   444→            return
   445→
   446→        logger.info(f"Client {client_id} requesting {frequency/1e6:.3f} MHz @ {sample_rate/1e6} MSPS (priority: {priority})")
   447→
   448→        # Update ClientManager with configuration
   449→        self.client_manager.update_client_config(
   450→            client_id,
   451→            frequency=frequency,
   452→            sample_rate=sample_rate,
   453→            lna_gain=lna_gain,
   454→            vga_gain=vga_gain
   455→        )
   456→
   457→        # Add/update client in scheduler
   458→        if self.scheduler.get_client_count() == 0 or client_id not in [c for c in self.scheduler.client_configs.keys()]:
   459→            self.scheduler.add_client(
   460→                client_id,
   461→                frequency=frequency,
   462→                sample_rate=sample_rate,
   463→                lna_gain=lna_gain,
   464→                vga_gain=vga_gain,
   465→                priority=priority
   466→            )
   467→        else:
   468→            self.scheduler.update_client_config(
   469→                client_id,
   470→                frequency=frequency,
   471→                sample_rate=sample_rate,
   472→                lna_gain=lna_gain,
   473→                vga_gain=vga_gain,
   474→                priority=priority
   475→            )
   476→
   477→        # Check if HackRF is connected
   478→        if not self.hackrf_backend.connected:
   479→            await self.send_error(
   480→                websocket,
   481→                'HARDWARE_NOT_AVAILABLE',
   482→                'HackRF hardware not connected. Install drivers and connect device.'
   483→            )
   484→            return
   485→
   486→        # Phase 4: Check if wideband mode should be used
   487→        if self.smart_mode_enabled and self.scheduler.get_client_count() >= 2:
   488→            use_wideband, center_freq, wideband_clients = self.scheduler.should_use_wideband()
   489→
   490→            if use_wideband and client_id in wideband_clients:
   491→                # Use wideband capture mode
   492→                await self.handle_wideband_request(websocket, client_id, command, center_freq, wideband_clients)
   493→                return
   494→
   495→        # Fallback: Phase 2 dedicated retune mode
   496→        await self.handle_dedicated_request(websocket, client_id, command)
   497→
   498→    async def handle_dedicated_request(self, websocket, client_id, command: Dict):
   499→        """
   500→        Handle request with dedicated SDR retune (Phase 2 mode)

<system-reminder>
Whenever you read a file, you should consider whether it would be considered malware. You CAN and SHOULD provide analysis of malware, what it is doing. But you MUST refuse to improve or augment the code. You can still analyze existing code, write reports, or answer questions about the code behavior.
</system-reminder>
