"""
Ken Bot V2 – Fun Cog
coinflip, dice, rps, guessnumber, trivia, meme, joke, 8ball,
ship, iq, rate, reverse, poll, giveaway
"""

import random
import asyncio
import json
import time

import discord
from discord import app_commands
from discord.ext import commands
import aiohttp

import config
from database import db
from utils.embeds import success, error
from views.buttons import PollView, GiveawayView
from utils.helpers import parse_duration, humanise_seconds


EIGHT_BALL_RESPONSES = [
    "It is certain.", "It is decidedly so.", "Without a doubt.",
    "Yes, definitely.", "You may rely on it.", "As I see it, yes.",
    "Most likely.", "Outlook good.", "Yes.", "Signs point to yes.",
    "Reply hazy, try again.", "Ask again later.", "Better not tell you now.",
    "Cannot predict now.", "Concentrate and ask again.",
    "Don't count on it.", "My reply is no.", "My sources say no.",
    "Outlook not so good.", "Very doubtful.",
]

TRIVIA_QUESTIONS = [
    {"q": "What is the capital of France?", "a": "paris", "options": ["London", "Berlin", "Paris", "Madrid"]},
    {"q": "How many sides does a hexagon have?", "a": "6", "options": ["5", "6", "7", "8"]},
    {"q": "What planet is known as the Red Planet?", "a": "mars", "options": ["Venus", "Mars", "Jupiter", "Saturn"]},
    {"q": "Who wrote Romeo and Juliet?", "a": "shakespeare", "options": ["Dickens", "Hemingway", "Shakespeare", "Austen"]},
    {"q": "What is the chemical symbol for gold?", "a": "au", "options": ["Go", "Gd", "Au", "Ag"]},
    {"q": "How many continents are there?", "a": "7", "options": ["5", "6", "7", "8"]},
    {"q": "What is the largest ocean?", "a": "pacific", "options": ["Atlantic", "Indian", "Arctic", "Pacific"]},
    {"q": "What year did World War II end?", "a": "1945", "options": ["1943", "1944", "1945", "1946"]},
]

JOKES = [
    "Why don't scientists trust atoms? Because they make up everything!",
    "I told my wife she was drawing her eyebrows too high. She looked surprised.",
    "Why did the scarecrow win an award? He was outstanding in his field.",
    "I'm reading a book on anti-gravity. It's impossible to put down!",
    "Why don't eggs tell jokes? They'd crack each other up.",
    "I used to hate facial hair but then it grew on me.",
    "What do you call a fish without eyes? A fsh!",
    "Did you hear about the mathematician who's afraid of negative numbers? He'll stop at nothing to avoid them!",
]


class Fun(commands.Cog, name="Fun"):
    """🎮 Fun and games."""

    def __init__(self, bot):
        self.bot = bot
        self._trivia_active: set = set()
        self._guess_active: dict = {}

    # ── Coinflip ──────────────────────────────────────────────────────────────

    @app_commands.command(name="coinflip", description="Flip a coin")
    async def coinflip(self, interaction: discord.Interaction, bet: int = 0):
        result = random.choice(["Heads 🪙", "Tails 🔵"])
        embed = discord.Embed(title="🪙 Coin Flip", description=f"**{result}!**", colour=config.COLOUR_PRIMARY)
        if bet > 0:
            row = await db.get_economy(interaction.guild_id, interaction.user.id)
            if row["wallet"] < bet:
                return await interaction.response.send_message(embed=error("Insufficient balance."), ephemeral=True)
            won = random.random() < 0.5
            change = bet if won else -bet
            await db.update_wallet(interaction.guild_id, interaction.user.id, change)
            embed.add_field(name="Bet Result", value=f"{'Won' if won else 'Lost'} **{abs(change):,}** coins!")
        await interaction.response.send_message(embed=embed)

    @commands.command(name="coinflip", aliases=["cf"])
    async def coinflip_prefix(self, ctx, bet: int = 0):
        result = random.choice(["Heads 🪙", "Tails 🔵"])
        await ctx.send(f"🪙 **{result}!**")

    # ── Dice ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="dice", description="Roll one or more dice")
    @app_commands.describe(dice="Format: NdS e.g. 2d6 for two 6-sided dice")
    async def dice(self, interaction: discord.Interaction, dice: str = "1d6"):
        try:
            n, s = dice.lower().split("d")
            n, s = int(n), int(s)
            assert 1 <= n <= 20 and 2 <= s <= 100
        except Exception:
            return await interaction.response.send_message(embed=error("Format: `NdS` e.g. `2d6`"), ephemeral=True)
        rolls = [random.randint(1, s) for _ in range(n)]
        embed = discord.Embed(
            title=f"🎲 Rolling {dice}",
            description=f"**Rolls:** {', '.join(str(r) for r in rolls)}\n**Total:** {sum(rolls)}",
            colour=config.COLOUR_PRIMARY,
        )
        await interaction.response.send_message(embed=embed)

    # ── Rock Paper Scissors ───────────────────────────────────────────────────

    @app_commands.command(name="rps", description="Play Rock Paper Scissors")
    @app_commands.choices(choice=[
        app_commands.Choice(name="Rock 🪨", value="rock"),
        app_commands.Choice(name="Paper 📄", value="paper"),
        app_commands.Choice(name="Scissors ✂️", value="scissors"),
    ])
    async def rps(self, interaction: discord.Interaction, choice: str):
        bot_choice = random.choice(["rock", "paper", "scissors"])
        emojis = {"rock": "🪨", "paper": "📄", "scissors": "✂️"}
        beats = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
        if choice == bot_choice:
            result, colour = "It's a tie! 🤝", config.COLOUR_WARNING
        elif beats[choice] == bot_choice:
            result, colour = "You win! 🎉", config.COLOUR_SUCCESS
        else:
            result, colour = "I win! 😈", config.COLOUR_ERROR
        embed = discord.Embed(
            title="✂️ Rock Paper Scissors",
            description=f"You: **{emojis[choice]} {choice}**\nMe: **{emojis[bot_choice]} {bot_choice}**\n\n**{result}**",
            colour=colour,
        )
        await interaction.response.send_message(embed=embed)

    # ── Guess Number ──────────────────────────────────────────────────────────

    @app_commands.command(name="guessnumber", description="Play a number guessing game")
    async def guessnumber(self, interaction: discord.Interaction, max_number: int = 100):
        if interaction.channel_id in self._guess_active:
            return await interaction.response.send_message(embed=error("A game is already active in this channel!"), ephemeral=True)
        number = random.randint(1, max_number)
        self._guess_active[interaction.channel_id] = number
        await interaction.response.send_message(
            embed=discord.Embed(
                title="🔢 Guess the Number!",
                description=f"I'm thinking of a number between **1** and **{max_number}**. You have **30 seconds** and **5 guesses**!",
                colour=config.COLOUR_PRIMARY,
            )
        )
        attempts = 5

        def check(m):
            return m.channel == interaction.channel and m.content.isdigit()

        for _ in range(attempts):
            try:
                msg = await self.bot.wait_for("message", check=check, timeout=30)
                guess = int(msg.content)
                if guess == number:
                    del self._guess_active[interaction.channel_id]
                    return await msg.reply(embed=success(f"🎉 Correct! The number was **{number}**!"))
                elif guess < number:
                    await msg.reply(f"📈 Too low! Try higher.")
                else:
                    await msg.reply(f"📉 Too high! Try lower.")
            except asyncio.TimeoutError:
                break

        self._guess_active.pop(interaction.channel_id, None)
        await interaction.channel.send(embed=error(f"Game over! The number was **{number}**."))

    # ── Trivia ────────────────────────────────────────────────────────────────

    @app_commands.command(name="trivia", description="Answer a trivia question")
    async def trivia(self, interaction: discord.Interaction):
        if interaction.channel_id in self._trivia_active:
            return await interaction.response.send_message(embed=error("Trivia already active here!"), ephemeral=True)
        self._trivia_active.add(interaction.channel_id)
        q = random.choice(TRIVIA_QUESTIONS)
        opts = q["options"].copy()
        random.shuffle(opts)
        letters = ["A", "B", "C", "D"]
        options_text = "\n".join(f"**{letters[i]}.** {opt}" for i, opt in enumerate(opts))
        correct_letter = letters[opts.index(next(o for o in opts if o.lower() == q["a"].lower()))]
        embed = discord.Embed(title="🧠 Trivia", description=f"**{q['q']}**\n\n{options_text}", colour=config.COLOUR_INFO)
        embed.set_footer(text="Type the letter of your answer (e.g. A)")
        await interaction.response.send_message(embed=embed)

        def check(m):
            return (m.channel == interaction.channel and
                    m.author == interaction.user and
                    m.content.upper() in letters)

        try:
            msg = await self.bot.wait_for("message", check=check, timeout=20)
            if msg.content.upper() == correct_letter:
                reward = random.randint(50, 150)
                await db.update_wallet(interaction.guild_id, interaction.user.id, reward)
                await msg.reply(embed=success(f"✅ Correct! You earned **{reward}** coins!"))
            else:
                await msg.reply(embed=error(f"❌ Wrong! The answer was **{correct_letter}**. ({q['a'].capitalize()})"))
        except asyncio.TimeoutError:
            await interaction.channel.send(embed=error(f"Time's up! The answer was **{correct_letter}**."))
        finally:
            self._trivia_active.discard(interaction.channel_id)

    # ── Meme ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="meme", description="Get a random meme")
    async def meme(self, interaction: discord.Interaction):
        await interaction.response.defer()
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get("https://meme-api.com/gimme") as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        embed = discord.Embed(title=data.get("title", "Meme"), colour=config.COLOUR_PRIMARY)
                        embed.set_image(url=data.get("url", ""))
                        embed.set_footer(text=f"👍 {data.get('ups', 0)} | r/{data.get('subreddit', 'memes')}")
                        return await interaction.followup.send(embed=embed)
        except Exception:
            pass
        await interaction.followup.send(embed=error("Couldn't fetch a meme right now. Try again later."))

    # ── Joke ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="joke", description="Get a random joke")
    async def joke(self, interaction: discord.Interaction):
        joke = random.choice(JOKES)
        embed = discord.Embed(title="😂 Joke", description=joke, colour=config.COLOUR_PRIMARY)
        await interaction.response.send_message(embed=embed)

    # ── 8Ball ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="8ball", description="Ask the magic 8-ball a question")
    async def eight_ball(self, interaction: discord.Interaction, question: str):
        response = random.choice(EIGHT_BALL_RESPONSES)
        embed = discord.Embed(
            title="🎱 Magic 8-Ball",
            colour=config.COLOUR_PRIMARY,
        )
        embed.add_field(name="Question", value=question, inline=False)
        embed.add_field(name="Answer", value=f"**{response}**", inline=False)
        await interaction.response.send_message(embed=embed)

    @commands.command(name="8ball", aliases=["ask"])
    async def eight_ball_prefix(self, ctx, *, question: str):
        await ctx.send(embed=discord.Embed(
            title="🎱 Magic 8-Ball",
            description=f"**Q:** {question}\n**A:** {random.choice(EIGHT_BALL_RESPONSES)}",
            colour=config.COLOUR_PRIMARY,
        ))

    # ── Ship ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="ship", description="Check compatibility between two members")
    async def ship(self, interaction: discord.Interaction, member1: discord.Member, member2: discord.Member = None):
        target2 = member2 or interaction.user
        score = random.randint(0, 100)
        bar_filled = int(score / 10)
        bar = "💗" * bar_filled + "🖤" * (10 - bar_filled)
        embed = discord.Embed(title="💕 Shipping", colour=config.COLOUR_INFO)
        embed.description = (
            f"**{member1.display_name}** ❤️ **{target2.display_name}**\n\n"
            f"{bar}\n**Compatibility: {score}%**"
        )
        await interaction.response.send_message(embed=embed)

    # ── IQ ────────────────────────────────────────────────────────────────────

    @app_commands.command(name="iq", description="Check a member's IQ")
    async def iq(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        iq = random.randint(1, 200)
        embed = discord.Embed(
            title="🧠 IQ Test",
            description=f"{target.mention}'s IQ is **{iq}**!\n{'🌟 Genius!' if iq > 150 else '🤯 Very smart!' if iq > 120 else '😎 Above average!' if iq > 100 else '😐 Average!' if iq > 80 else '🥴 Below average...' if iq > 50 else '🪨 Rock-level IQ!'}",
            colour=config.COLOUR_PRIMARY,
        )
        await interaction.response.send_message(embed=embed)

    # ── Rate ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="rate", description="Rate anything out of 10")
    async def rate(self, interaction: discord.Interaction, thing: str):
        rating = random.uniform(0, 10)
        embed = discord.Embed(
            title="⭐ Rating",
            description=f"I rate **{thing}** a **{rating:.1f}/10**!",
            colour=config.COLOUR_PRIMARY,
        )
        await interaction.response.send_message(embed=embed)

    # ── Reverse ───────────────────────────────────────────────────────────────

    @app_commands.command(name="reverse", description="Reverse some text")
    async def reverse(self, interaction: discord.Interaction, text: str):
        await interaction.response.send_message(
            embed=discord.Embed(description=f"🔄 **{text[::-1]}**", colour=config.COLOUR_PRIMARY)
        )

    # ── Poll ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="poll", description="Create a Yes/No poll")
    async def poll(self, interaction: discord.Interaction, question: str):
        embed = discord.Embed(title="📊 Poll", description=question, colour=config.COLOUR_PRIMARY)
        embed.set_footer(text=f"Created by {interaction.user.display_name}")
        await interaction.response.send_message(embed=embed, view=PollView(question, interaction.user.id))

    # ── Giveaway ──────────────────────────────────────────────────────────────

    @app_commands.command(name="giveaway", description="Start a giveaway")
    @app_commands.default_permissions(manage_guild=True)
    async def giveaway(self, interaction: discord.Interaction, duration: str, winners: int, prize: str):
        secs = parse_duration(duration)
        if not secs:
            return await interaction.response.send_message(embed=error("Invalid duration. Use e.g. `1h30m`."), ephemeral=True)
        ends_at = int(time.time()) + secs
        embed = discord.Embed(
            title="🎉 GIVEAWAY",
            description=f"**Prize:** {prize}\n**Winners:** {winners}\n**Ends:** <t:{ends_at}:R>\n**Hosted by:** {interaction.user.mention}",
            colour=config.COLOUR_SUCCESS,
        )
        embed.set_footer(text="Click the button to enter!")
        await interaction.response.send_message("Starting giveaway…", ephemeral=True)
        msg = await interaction.channel.send(embed=embed, view=GiveawayView())
        await db.execute(
            "INSERT INTO giveaways (guild_id, channel_id, message_id, host_id, prize, winners_count, ends_at) VALUES (?,?,?,?,?,?,?)",
            (interaction.guild_id, interaction.channel_id, msg.id, interaction.user.id, prize, winners, ends_at),
        )
        # Schedule end
        await asyncio.sleep(secs)
        await self._end_giveaway(msg, winners, prize, interaction.user)

    async def _end_giveaway(self, msg: discord.Message, winners_count: int, prize: str, host: discord.Member):
        row = await db.fetchone("SELECT * FROM giveaways WHERE message_id=?", (msg.id,))
        if not row or row["ended"]:
            return
        entries = json.loads(row["entries"])
        await db.execute("UPDATE giveaways SET ended=1 WHERE message_id=?", (msg.id,))
        if not entries:
            embed = discord.Embed(title="🎉 Giveaway Ended", description="No entries — no winner.", colour=config.COLOUR_ERROR)
            return await msg.edit(embed=embed, view=None)
        winners = random.sample(entries, min(winners_count, len(entries)))
        winner_mentions = ", ".join(f"<@{w}>" for w in winners)
        embed = discord.Embed(
            title="🎉 Giveaway Ended!",
            description=f"**Prize:** {prize}\n**Winners:** {winner_mentions}\n**Hosted by:** {host.mention}",
            colour=config.COLOUR_SUCCESS,
        )
        await msg.edit(embed=embed, view=None)
        await msg.channel.send(f"🎊 Congratulations {winner_mentions}! You won **{prize}**!")

    @app_commands.command(name="reroll", description="Reroll a giveaway winner")
    @app_commands.default_permissions(manage_guild=True)
    async def reroll(self, interaction: discord.Interaction, message_id: str):
        try:
            mid = int(message_id)
        except ValueError:
            return await interaction.response.send_message(embed=error("Invalid message ID."), ephemeral=True)
        row = await db.fetchone("SELECT * FROM giveaways WHERE message_id=?", (mid,))
        if not row:
            return await interaction.response.send_message(embed=error("Giveaway not found."), ephemeral=True)
        entries = json.loads(row["entries"])
        if not entries:
            return await interaction.response.send_message(embed=error("No entries to reroll."), ephemeral=True)
        winner = random.choice(entries)
        await interaction.response.send_message(f"🎊 New winner: <@{winner}>! Congratulations!")


async def setup(bot):
    await bot.add_cog(Fun(bot))
