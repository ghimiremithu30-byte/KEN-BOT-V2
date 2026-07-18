"""
Ken Bot V2 – Music Cog
play, pause, resume, skip, stop, queue, loop, shuffle, volume, now_playing
Uses wavelink 2.x for Lavalink integration.
"""

import discord
from discord import app_commands
from discord.ext import commands

import config
from utils.embeds import success, error

try:
    import wavelink
    WAVELINK_AVAILABLE = True
except ImportError:
    WAVELINK_AVAILABLE = False


class Music(commands.Cog, name="Music"):
    """🎵 Music commands powered by Lavalink."""

    def __init__(self, bot):
        self.bot = bot
        if WAVELINK_AVAILABLE:
            bot.loop.create_task(self._connect_nodes())

    async def _connect_nodes(self):
        await self.bot.wait_until_ready()
        try:
            await wavelink.NodePool.create_node(
                bot=self.bot,
                host=config.LAVALINK_HOST,
                port=config.LAVALINK_PORT,
                password=config.LAVALINK_PASSWORD,
            )
        except Exception as e:
            import logging
            logging.getLogger("kenbot.music").warning("Lavalink connection failed: %s", e)

    def _get_player(self, guild: discord.Guild):
        if not WAVELINK_AVAILABLE:
            return None
        return wavelink.NodePool.get_node().get_player(guild.id) if wavelink.NodePool.nodes else None

    # ── Join helper ───────────────────────────────────────────────────────────

    async def _join(self, interaction: discord.Interaction):
        if not interaction.user.voice:
            return None, "You must be in a voice channel."
        if not WAVELINK_AVAILABLE:
            return None, "Music module is not available (wavelink not installed)."
        vc = interaction.user.voice.channel
        player = self._get_player(interaction.guild)
        if player and player.is_connected():
            return player, None
        player = await vc.connect(cls=wavelink.Player)
        return player, None

    # ── Play ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="play", description="Play a song by name or URL")
    async def play(self, interaction: discord.Interaction, query: str):
        if not WAVELINK_AVAILABLE:
            return await interaction.response.send_message(
                embed=error("Music is unavailable. Install `wavelink` and set up Lavalink."), ephemeral=True
            )
        player, err = await self._join(interaction)
        if err:
            return await interaction.response.send_message(embed=error(err), ephemeral=True)
        await interaction.response.defer()
        try:
            tracks = await wavelink.YouTubeTrack.search(query)
            if not tracks:
                return await interaction.followup.send(embed=error("No results found."))
            track = tracks[0]
            if player.is_playing():
                player.queue.put(track)
                embed = discord.Embed(
                    title="🎵 Added to Queue",
                    description=f"[{track.title}]({track.uri})",
                    colour=config.COLOUR_MUSIC,
                )
            else:
                await player.play(track)
                embed = discord.Embed(
                    title="🎵 Now Playing",
                    description=f"[{track.title}]({track.uri})",
                    colour=config.COLOUR_MUSIC,
                )
            dur = track.duration
            embed.add_field(name="Duration", value=f"{dur // 60}:{dur % 60:02d}")
            if hasattr(track, "thumb"):
                embed.set_thumbnail(url=track.thumb)
            await interaction.followup.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(embed=error(f"Error: {e}"))

    @commands.command(name="play", aliases=["p"])
    async def play_prefix(self, ctx, *, query: str):
        if not WAVELINK_AVAILABLE:
            return await ctx.send(embed=error("Music unavailable."))
        if not ctx.author.voice:
            return await ctx.send(embed=error("Join a voice channel first."))
        player = self._get_player(ctx.guild) or await ctx.author.voice.channel.connect(cls=wavelink.Player)
        tracks = await wavelink.YouTubeTrack.search(query)
        if not tracks:
            return await ctx.send(embed=error("No results found."))
        track = tracks[0]
        if player.is_playing():
            player.queue.put(track)
            await ctx.send(embed=discord.Embed(title="➕ Added to Queue", description=track.title, colour=config.COLOUR_MUSIC))
        else:
            await player.play(track)
            await ctx.send(embed=discord.Embed(title="🎵 Now Playing", description=track.title, colour=config.COLOUR_MUSIC))

    # ── Pause ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="pause", description="Pause the current track")
    async def pause(self, interaction: discord.Interaction):
        player = self._get_player(interaction.guild)
        if not player or not player.is_playing():
            return await interaction.response.send_message(embed=error("Nothing is playing."), ephemeral=True)
        await player.pause()
        await interaction.response.send_message(embed=success("⏸ Paused."))

    # ── Resume ────────────────────────────────────────────────────────────────

    @app_commands.command(name="resume", description="Resume the current track")
    async def resume(self, interaction: discord.Interaction):
        player = self._get_player(interaction.guild)
        if not player:
            return await interaction.response.send_message(embed=error("Nothing is playing."), ephemeral=True)
        await player.resume()
        await interaction.response.send_message(embed=success("▶️ Resumed."))

    # ── Skip ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="skip", description="Skip the current track")
    async def skip(self, interaction: discord.Interaction):
        player = self._get_player(interaction.guild)
        if not player or not player.is_playing():
            return await interaction.response.send_message(embed=error("Nothing to skip."), ephemeral=True)
        await player.stop()
        await interaction.response.send_message(embed=success("⏭ Skipped."))

    # ── Stop ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="stop", description="Stop music and disconnect")
    async def stop(self, interaction: discord.Interaction):
        player = self._get_player(interaction.guild)
        if not player:
            return await interaction.response.send_message(embed=error("Not connected."), ephemeral=True)
        await player.disconnect()
        await interaction.response.send_message(embed=success("⏹ Stopped and disconnected."))

    # ── Queue ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="queue", description="View the current queue")
    async def queue_cmd(self, interaction: discord.Interaction):
        player = self._get_player(interaction.guild)
        if not player:
            return await interaction.response.send_message(embed=error("Not connected."), ephemeral=True)
        embed = discord.Embed(title="🎵 Music Queue", colour=config.COLOUR_MUSIC)
        if player.track:
            embed.add_field(
                name="▶ Now Playing",
                value=f"[{player.track.title}]({player.track.uri})",
                inline=False,
            )
        queue = list(player.queue)
        if queue:
            q_text = "\n".join(f"`{i+1}.` [{t.title}]({t.uri})" for i, t in enumerate(queue[:10]))
            embed.add_field(name=f"Up Next ({len(queue)} tracks)", value=q_text, inline=False)
        else:
            embed.add_field(name="Up Next", value="Queue is empty.", inline=False)
        await interaction.response.send_message(embed=embed)

    # ── Loop ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="loop", description="Toggle queue loop")
    async def loop(self, interaction: discord.Interaction):
        player = self._get_player(interaction.guild)
        if not player:
            return await interaction.response.send_message(embed=error("Not connected."), ephemeral=True)
        player.queue.loop = not player.queue.loop
        state = "enabled" if player.queue.loop else "disabled"
        await interaction.response.send_message(embed=success(f"🔁 Loop {state}."))

    # ── Shuffle ───────────────────────────────────────────────────────────────

    @app_commands.command(name="shuffle", description="Shuffle the queue")
    async def shuffle(self, interaction: discord.Interaction):
        player = self._get_player(interaction.guild)
        if not player:
            return await interaction.response.send_message(embed=error("Not connected."), ephemeral=True)
        player.queue.shuffle()
        await interaction.response.send_message(embed=success("🔀 Queue shuffled."))

    # ── Volume ────────────────────────────────────────────────────────────────

    @app_commands.command(name="volume", description="Set player volume (0–200)")
    async def volume(self, interaction: discord.Interaction, volume: int):
        player = self._get_player(interaction.guild)
        if not player:
            return await interaction.response.send_message(embed=error("Not connected."), ephemeral=True)
        volume = max(0, min(volume, config.MUSIC_VOLUME_MAX))
        await player.set_volume(volume)
        await interaction.response.send_message(embed=success(f"🔊 Volume set to **{volume}%**."))

    # ── Now Playing ───────────────────────────────────────────────────────────

    @app_commands.command(name="nowplaying", description="Show the current track")
    async def nowplaying(self, interaction: discord.Interaction):
        player = self._get_player(interaction.guild)
        if not player or not player.track:
            return await interaction.response.send_message(embed=error("Nothing is playing."), ephemeral=True)
        track = player.track
        pos = player.position
        dur = track.duration
        bar_len = 20
        filled = int(bar_len * pos / max(dur, 1))
        bar = "─" * filled + "●" + "─" * (bar_len - filled)
        pos_str = f"{int(pos) // 60}:{int(pos) % 60:02d}"
        dur_str = f"{dur // 60}:{dur % 60:02d}"
        embed = discord.Embed(title="🎵 Now Playing", description=f"[{track.title}]({track.uri})", colour=config.COLOUR_MUSIC)
        embed.add_field(name="Progress", value=f"`{pos_str} {bar} {dur_str}`", inline=False)
        embed.add_field(name="Volume", value=f"{player.volume}%", inline=True)
        if hasattr(track, "thumb"):
            embed.set_thumbnail(url=track.thumb)
        await interaction.response.send_message(embed=embed)

    # ── Listeners ─────────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_wavelink_track_end(self, player, track, reason):
        """Auto-play next track."""
        if not player.queue.is_empty:
            next_track = player.queue.get()
            await player.play(next_track)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before, after):
        """Disconnect if everyone leaves the voice channel."""
        player = self._get_player(member.guild)
        if not player or not player.channel:
            return
        if len([m for m in player.channel.members if not m.bot]) == 0:
            await player.disconnect()


async def setup(bot):
    await bot.add_cog(Music(bot))
