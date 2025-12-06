#!/usr/bin/env python3
"""
CLI interface for SDR control - designed for Claude Code integration

Usage examples:
    # Set frequency
    python sdr_control.py --backend portapack --port COM3 set-freq 433.92

    # Get status
    python sdr_control.py --backend portapack get-status

    # List apps
    python sdr_control.py --backend portapack list-apps

    # Start app
    python sdr_control.py --backend portapack start-app rx_freq
"""

import sys
import click
from src.claude_sdr import UnifiedSDRController, SDRBackend, Modulation


@click.group()
@click.option('--backend', type=click.Choice(['portapack', 'sdrsharp', 'sdrconsole', 'hackrf']),
              required=True, help='SDR backend to use')
@click.option('--port', default='COM3', help='Serial port or network port')
@click.option('--host', default='localhost', help='Network host (for TCP connections)')
@click.pass_context
def cli(ctx, backend, port, host):
    """Claude SDR Control CLI - Natural language control for SDR"""
    ctx.ensure_object(dict)
    ctx.obj['backend'] = SDRBackend(backend)
    ctx.obj['port'] = port
    ctx.obj['host'] = host


@cli.command()
@click.argument('frequency', type=float)
@click.pass_context
def set_freq(ctx, frequency):
    """
    Set frequency (MHz)

    Example: sdr_control.py --backend portapack set-freq 433.92
    """
    try:
        with UnifiedSDRController(
            backend=ctx.obj['backend'],
            connection_params={'port': ctx.obj['port'], 'host': ctx.obj['host']}
        ) as sdr:
            freq_hz = frequency * 1e6
            success = sdr.set_frequency(freq_hz)
            if success:
                click.echo(f"[OK] Frequency set to {frequency} MHz")
            else:
                click.echo(f"[ERROR] Failed to set frequency", err=True)
                sys.exit(1)
    except Exception as e:
        click.echo(f"[ERROR] {e}", err=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def get_status(ctx):
    """
    Get current SDR status

    Example: sdr_control.py --backend portapack get-status
    """
    try:
        with UnifiedSDRController(
            backend=ctx.obj['backend'],
            connection_params={'port': ctx.obj['port']}
        ) as sdr:
            status = sdr.get_status()
            click.echo(f"Frequency: {status.frequency/1e6:.3f} MHz")
            if status.modulation:
                click.echo(f"Modulation: {status.modulation.value}")
            if status.current_app:
                click.echo(f"Current App: {status.current_app}")
            if status.signal_strength:
                click.echo(f"Signal: {status.signal_strength:.1f} dBm")
    except Exception as e:
        click.echo(f"[ERROR] {e}", err=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def list_apps(ctx):
    """
    List available apps (PortaPack only)

    Example: sdr_control.py --backend portapack list-apps
    """
    if ctx.obj['backend'] != SDRBackend.PORTAPACK:
        click.echo("[ERROR] list-apps only available for PortaPack backend", err=True)
        sys.exit(1)

    try:
        with UnifiedSDRController(
            backend=ctx.obj['backend'],
            connection_params={'port': ctx.obj['port']}
        ) as sdr:
            apps = sdr.list_apps()
            if not apps:
                click.echo("No apps found")
                return

            click.echo(f"Found {len(apps)} apps:\n")
            for app in apps:
                click.echo(f"  {app['short_name']:15s} - {app['full_name']:30s} [{app['category']}]")
    except Exception as e:
        click.echo(f"[ERROR] {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument('app_name')
@click.pass_context
def start_app(ctx, app_name):
    """
    Start an app (PortaPack only)

    Example: sdr_control.py --backend portapack start-app rx_freq
    """
    if ctx.obj['backend'] != SDRBackend.PORTAPACK:
        click.echo("[ERROR] start-app only available for PortaPack backend", err=True)
        sys.exit(1)

    try:
        with UnifiedSDRController(
            backend=ctx.obj['backend'],
            connection_params={'port': ctx.obj['port']}
        ) as sdr:
            success = sdr.start_app(app_name)
            if success:
                click.echo(f"[OK] Started app: {app_name}")
            else:
                click.echo(f"[ERROR] Failed to start app: {app_name}", err=True)
                sys.exit(1)
    except Exception as e:
        click.echo(f"[ERROR] {e}", err=True)
        sys.exit(1)


@cli.command()
@click.argument('text')
@click.pass_context
def send_keyboard(ctx, text):
    """
    Send keyboard input (PortaPack only)

    Example: sdr_control.py --backend portapack send-keyboard "433920000"
    """
    if ctx.obj['backend'] != SDRBackend.PORTAPACK:
        click.echo("[ERROR] send-keyboard only available for PortaPack backend", err=True)
        sys.exit(1)

    try:
        with UnifiedSDRController(
            backend=ctx.obj['backend'],
            connection_params={'port': ctx.obj['port']}
        ) as sdr:
            success = sdr.send_keyboard(text)
            if success:
                click.echo(f"[OK] Sent keyboard input: {text}")
            else:
                click.echo(f"[ERROR] Failed to send keyboard input", err=True)
                sys.exit(1)
    except Exception as e:
        click.echo(f"[ERROR] {e}", err=True)
        sys.exit(1)


@cli.command()
@click.pass_context
def test_connection(ctx):
    """
    Test connection to SDR

    Example: sdr_control.py --backend portapack test-connection
    """
    try:
        click.echo(f"Testing connection to {ctx.obj['backend'].value} on {ctx.obj['port']}...")

        with UnifiedSDRController(
            backend=ctx.obj['backend'],
            connection_params={'port': ctx.obj['port']}
        ) as sdr:
            click.echo("[OK] Connection successful!")

            # Try to get status
            status = sdr.get_status()
            click.echo(f"[OK] Status read successful (freq: {status.frequency/1e6:.3f} MHz)")

    except Exception as e:
        click.echo(f"[ERROR] Connection failed: {e}", err=True)
        sys.exit(1)


if __name__ == '__main__':
    cli()
