"""
Ken Bot V2 – Economy Cog
balance, daily, weekly, work, beg, crime, rob, deposit, withdraw,
bank, shop, buy, sell, inventory, transfer, leaderboard, admin money,
daily streak
"""

import time
import random
import json

import discord
from discord import app_commands
from discord.ext import commands

import config
from database import db
from utils.embeds import economy, error, success
from utils.helpers import format_money, humanise_seconds


WORK_PHRASES = [
    "You worked as a programmer and earned",
    "You delivered pizzas and earned",
    "You mowed lawns and earned",
    "You fixed computers and earned",
    "You drove for a rideshare and earned",
    "You tutored students and earned",
    "You freelanced as a designer and earned",
]

BEG_PHRASES = [
    "A kind stranger gave you",
    "You found a crumpled bill and got",
    "Someone tossed their change, netting you",
    "A generous passerby donated",
]

CRIME_PHRASES = [
    "You pickpocketed a tourist and stole",
    "You hacked a vending machine and got",
    "You ran a scam and pocketed",
    "You found a wallet and kept",
]

CRIME_FAIL = [
    "The police caught you! You paid a fine of",
    "Your scheme backfired. You lost",
    "You got caught shoplifting. Fine of",
]


def _cd_left(last: int, cooldown: int) -> int:
    return max(0, cooldown - (int(time.time()) - last))


class Economy(commands.Cog, name="Economy"):
    """💰 Economy system."""

    def __init__(self, bot):
        self.bot = bot

    # ── Balance ───────────────────────────────────────────────────────────────

    @app_commands.command(name="balance", description="Check your or another member's balance")
    async def balance(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        row = await db.get_economy(interaction.guild_id, target.id)
        embed = economy(f"💰 {target.display_name}'s Balance",
                        f"**Wallet:** {row['wallet']:,} coins\n**Bank:** {row['bank']:,} coins\n**Total:** {row['wallet'] + row['bank']:,} coins")
        embed.set_thumbnail(url=target.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @commands.command(name="balance", aliases=["bal", "money"])
    async def balance_prefix(self, ctx, member: discord.Member = None):
        target = member or ctx.author
        row = await db.get_economy(ctx.guild.id, target.id)
        embed = economy(f"💰 {target.display_name}'s Balance",
                        f"**Wallet:** {row['wallet']:,}\n**Bank:** {row['bank']:,}")
        await ctx.send(embed=embed)

    # ── Daily ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="daily", description="Claim your daily reward")
    async def daily(self, interaction: discord.Interaction):
        row = await db.get_economy(interaction.guild_id, interaction.user.id)
        left = _cd_left(row["last_daily"], config.COOLDOWN_DAILY)
        if left > 0:
            return await interaction.response.send_message(
                embed=error(f"Come back in **{humanise_seconds(left)}**."), ephemeral=True
            )
        streak = row["daily_streak"]
        # Check if streak is still valid (within 48h of last claim)
        if time.time() - row["last_daily"] > 172800:
            streak = 0
        streak += 1
        bonus = min(streak, 30) * config.DAILY_STREAK_BONUS
        amount = config.DAILY_AMOUNT + bonus
        await db.execute(
            "UPDATE economy SET wallet=wallet+?, last_daily=?, daily_streak=? WHERE guild_id=? AND user_id=?",
            (amount, int(time.time()), streak, interaction.guild_id, interaction.user.id),
        )
        embed = economy("📅 Daily Reward",
                        f"You claimed your daily **{amount:,}** coins!\n"
                        f"🔥 Streak: **{streak}** days (+{bonus:,} bonus)")
        await interaction.response.send_message(embed=embed)

    @commands.command(name="daily")
    async def daily_prefix(self, ctx):
        row = await db.get_economy(ctx.guild.id, ctx.author.id)
        left = _cd_left(row["last_daily"], config.COOLDOWN_DAILY)
        if left > 0:
            return await ctx.send(embed=error(f"Come back in **{humanise_seconds(left)}**."))
        streak = (row["daily_streak"] + 1) if time.time() - row["last_daily"] <= 172800 else 1
        bonus = min(streak, 30) * config.DAILY_STREAK_BONUS
        amount = config.DAILY_AMOUNT + bonus
        await db.execute(
            "UPDATE economy SET wallet=wallet+?, last_daily=?, daily_streak=? WHERE guild_id=? AND user_id=?",
            (amount, int(time.time()), streak, ctx.guild.id, ctx.author.id),
        )
        await ctx.send(embed=economy("📅 Daily", f"You got **{amount:,}** coins! Streak: {streak}d"))

    # ── Weekly ────────────────────────────────────────────────────────────────

    @app_commands.command(name="weekly", description="Claim your weekly reward")
    async def weekly(self, interaction: discord.Interaction):
        row = await db.get_economy(interaction.guild_id, interaction.user.id)
        left = _cd_left(row["last_weekly"], config.COOLDOWN_WEEKLY)
        if left > 0:
            return await interaction.response.send_message(
                embed=error(f"Come back in **{humanise_seconds(left)}**."), ephemeral=True
            )
        await db.execute(
            "UPDATE economy SET wallet=wallet+?, last_weekly=? WHERE guild_id=? AND user_id=?",
            (config.WEEKLY_AMOUNT, int(time.time()), interaction.guild_id, interaction.user.id),
        )
        await interaction.response.send_message(
            embed=economy("📆 Weekly Reward", f"You claimed **{config.WEEKLY_AMOUNT:,}** coins!")
        )

    # ── Work ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="work", description="Work for money")
    async def work(self, interaction: discord.Interaction):
        row = await db.get_economy(interaction.guild_id, interaction.user.id)
        left = _cd_left(row["last_work"], config.COOLDOWN_WORK)
        if left > 0:
            return await interaction.response.send_message(
                embed=error(f"You're tired. Rest for **{humanise_seconds(left)}**."), ephemeral=True
            )
        amount = random.randint(config.WORK_MIN, config.WORK_MAX)
        await db.execute(
            "UPDATE economy SET wallet=wallet+?, last_work=? WHERE guild_id=? AND user_id=?",
            (amount, int(time.time()), interaction.guild_id, interaction.user.id),
        )
        phrase = random.choice(WORK_PHRASES)
        await interaction.response.send_message(
            embed=economy("💼 Work", f"{phrase} **{amount:,}** coins!")
        )

    @commands.command(name="work")
    async def work_prefix(self, ctx):
        row = await db.get_economy(ctx.guild.id, ctx.author.id)
        left = _cd_left(row["last_work"], config.COOLDOWN_WORK)
        if left > 0:
            return await ctx.send(embed=error(f"Rest for **{humanise_seconds(left)}**."))
        amount = random.randint(config.WORK_MIN, config.WORK_MAX)
        await db.execute(
            "UPDATE economy SET wallet=wallet+?, last_work=? WHERE guild_id=? AND user_id=?",
            (amount, int(time.time()), ctx.guild.id, ctx.author.id),
        )
        await ctx.send(embed=economy("💼 Work", f"{random.choice(WORK_PHRASES)} **{amount:,}** coins!"))

    # ── Beg ───────────────────────────────────────────────────────────────────

    @app_commands.command(name="beg", description="Beg for coins")
    @app_commands.checks.cooldown(1, config.COOLDOWN_BEG)
    async def beg(self, interaction: discord.Interaction):
        if random.random() < 0.3:
            return await interaction.response.send_message(embed=error("No one gave you anything. 😢"))
        amount = random.randint(config.BEG_MIN, config.BEG_MAX)
        await db.update_wallet(interaction.guild_id, interaction.user.id, amount)
        await interaction.response.send_message(
            embed=economy("🙏 Beg", f"{random.choice(BEG_PHRASES)} **{amount:,}** coins!")
        )

    # ── Crime ─────────────────────────────────────────────────────────────────

    @app_commands.command(name="crime", description="Commit a crime for big money (risky)")
    async def crime(self, interaction: discord.Interaction):
        row = await db.get_economy(interaction.guild_id, interaction.user.id)
        left = _cd_left(row["last_crime"], config.COOLDOWN_CRIME)
        if left > 0:
            return await interaction.response.send_message(
                embed=error(f"Lie low for **{humanise_seconds(left)}**."), ephemeral=True
            )
        await db.execute(
            "UPDATE economy SET last_crime=? WHERE guild_id=? AND user_id=?",
            (int(time.time()), interaction.guild_id, interaction.user.id),
        )
        if random.random() < 0.55:
            amount = random.randint(config.CRIME_MIN, config.CRIME_MAX)
            await db.update_wallet(interaction.guild_id, interaction.user.id, amount)
            await interaction.response.send_message(
                embed=economy("🦹 Crime", f"{random.choice(CRIME_PHRASES)} **{amount:,}** coins!")
            )
        else:
            fine = random.randint(50, 300)
            await db.update_wallet(interaction.guild_id, interaction.user.id, -fine)
            await interaction.response.send_message(
                embed=error(f"{random.choice(CRIME_FAIL)} **{fine:,}** coins.", "Crime Failed")
            )

    # ── Rob ───────────────────────────────────────────────────────────────────

    @app_commands.command(name="rob", description="Attempt to rob another member")
    async def rob(self, interaction: discord.Interaction, member: discord.Member):
        if member.id == interaction.user.id:
            return await interaction.response.send_message(embed=error("You can't rob yourself!"), ephemeral=True)
        rob_row = await db.get_economy(interaction.guild_id, interaction.user.id)
        left = _cd_left(rob_row["last_rob"], config.COOLDOWN_ROB)
        if left > 0:
            return await interaction.response.send_message(
                embed=error(f"Chill for **{humanise_seconds(left)}**."), ephemeral=True
            )
        target_row = await db.get_economy(interaction.guild_id, member.id)
        if target_row["wallet"] < config.ROB_MIN_BALANCE:
            return await interaction.response.send_message(
                embed=error(f"{member.mention} doesn't have enough coins to rob (min {config.ROB_MIN_BALANCE:,})."), ephemeral=True
            )
        await db.execute(
            "UPDATE economy SET last_rob=? WHERE guild_id=? AND user_id=?",
            (int(time.time()), interaction.guild_id, interaction.user.id),
        )
        if random.random() < config.ROB_SUCCESS:
            amount = random.randint(1, target_row["wallet"] // 2)
            await db.update_wallet(interaction.guild_id, member.id, -amount)
            await db.update_wallet(interaction.guild_id, interaction.user.id, amount)
            await interaction.response.send_message(
                embed=economy("🔫 Rob", f"You robbed **{member.display_name}** and got **{amount:,}** coins!")
            )
        else:
            fine = random.randint(100, 400)
            await db.update_wallet(interaction.guild_id, interaction.user.id, -fine)
            await interaction.response.send_message(
                embed=error(f"You got caught robbing {member.mention}! You paid a **{fine:,}** coin fine.", "Rob Failed")
            )

    # ── Deposit / Withdraw ────────────────────────────────────────────────────

    @app_commands.command(name="deposit", description="Deposit coins into your bank")
    async def deposit(self, interaction: discord.Interaction, amount: str):
        row = await db.get_economy(interaction.guild_id, interaction.user.id)
        amt = row["wallet"] if amount.lower() == "all" else int(amount)
        if amt <= 0 or amt > row["wallet"]:
            return await interaction.response.send_message(embed=error("Invalid amount."), ephemeral=True)
        await db.execute(
            "UPDATE economy SET wallet=wallet-?, bank=bank+? WHERE guild_id=? AND user_id=?",
            (amt, amt, interaction.guild_id, interaction.user.id),
        )
        await interaction.response.send_message(embed=success(f"Deposited **{amt:,}** coins into your bank.", "💳 Deposit"))

    @app_commands.command(name="withdraw", description="Withdraw coins from your bank")
    async def withdraw(self, interaction: discord.Interaction, amount: str):
        row = await db.get_economy(interaction.guild_id, interaction.user.id)
        amt = row["bank"] if amount.lower() == "all" else int(amount)
        if amt <= 0 or amt > row["bank"]:
            return await interaction.response.send_message(embed=error("Invalid amount."), ephemeral=True)
        await db.execute(
            "UPDATE economy SET wallet=wallet+?, bank=bank-? WHERE guild_id=? AND user_id=?",
            (amt, amt, interaction.guild_id, interaction.user.id),
        )
        await interaction.response.send_message(embed=success(f"Withdrew **{amt:,}** coins to your wallet.", "💳 Withdraw"))

    @commands.command(name="deposit", aliases=["dep"])
    async def deposit_prefix(self, ctx, amount: str):
        row = await db.get_economy(ctx.guild.id, ctx.author.id)
        amt = row["wallet"] if amount.lower() == "all" else int(amount)
        if amt <= 0 or amt > row["wallet"]:
            return await ctx.send(embed=error("Invalid amount."))
        await db.execute(
            "UPDATE economy SET wallet=wallet-?, bank=bank+? WHERE guild_id=? AND user_id=?",
            (amt, amt, ctx.guild.id, ctx.author.id),
        )
        await ctx.send(embed=success(f"Deposited **{amt:,}** coins.", "💳 Deposit"))

    @commands.command(name="withdraw", aliases=["with"])
    async def withdraw_prefix(self, ctx, amount: str):
        row = await db.get_economy(ctx.guild.id, ctx.author.id)
        amt = row["bank"] if amount.lower() == "all" else int(amount)
        if amt <= 0 or amt > row["bank"]:
            return await ctx.send(embed=error("Invalid amount."))
        await db.execute(
            "UPDATE economy SET wallet=wallet+?, bank=bank-? WHERE guild_id=? AND user_id=?",
            (amt, amt, ctx.guild.id, ctx.author.id),
        )
        await ctx.send(embed=success(f"Withdrew **{amt:,}** coins.", "💳 Withdraw"))

    # ── Transfer ──────────────────────────────────────────────────────────────

    @app_commands.command(name="transfer", description="Transfer coins to another member")
    async def transfer(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        if member.id == interaction.user.id:
            return await interaction.response.send_message(embed=error("Can't transfer to yourself."), ephemeral=True)
        if amount <= 0:
            return await interaction.response.send_message(embed=error("Amount must be positive."), ephemeral=True)
        row = await db.get_economy(interaction.guild_id, interaction.user.id)
        if row["wallet"] < amount:
            return await interaction.response.send_message(embed=error("Insufficient wallet balance."), ephemeral=True)
        await db.update_wallet(interaction.guild_id, interaction.user.id, -amount)
        await db.update_wallet(interaction.guild_id, member.id, amount)
        await interaction.response.send_message(
            embed=success(f"Transferred **{amount:,}** coins to {member.mention}.", "💸 Transfer")
        )

    # ── Shop ──────────────────────────────────────────────────────────────────

    @app_commands.command(name="shop", description="View the server shop")
    async def shop(self, interaction: discord.Interaction):
        items = await db.fetchall(
            "SELECT * FROM shop_items WHERE guild_id=?", (interaction.guild_id,)
        )
        if not items:
            return await interaction.response.send_message(embed=error("The shop is empty. Ask an admin to add items."))
        embed = discord.Embed(title="🛒 Server Shop", colour=config.COLOUR_ECONOMY)
        for item in items:
            stock = "∞" if item["stock"] == -1 else str(item["stock"])
            embed.add_field(
                name=f"#{item['id']} {item['name']} — {item['price']:,} coins",
                value=f"{item['description'] or 'No description'}\nStock: {stock}",
                inline=False,
            )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="buy", description="Buy an item from the shop")
    async def buy(self, interaction: discord.Interaction, item_id: int):
        item = await db.fetchone(
            "SELECT * FROM shop_items WHERE id=? AND guild_id=?", (item_id, interaction.guild_id)
        )
        if not item:
            return await interaction.response.send_message(embed=error("Item not found."), ephemeral=True)
        if item["stock"] == 0:
            return await interaction.response.send_message(embed=error("This item is out of stock."), ephemeral=True)
        row = await db.get_economy(interaction.guild_id, interaction.user.id)
        if row["wallet"] < item["price"]:
            return await interaction.response.send_message(
                embed=error(f"You need **{item['price']:,}** coins. You have **{row['wallet']:,}**."), ephemeral=True
            )
        await db.update_wallet(interaction.guild_id, interaction.user.id, -item["price"])
        if item["stock"] > 0:
            await db.execute("UPDATE shop_items SET stock=stock-1 WHERE id=?", (item_id,))
        await db.execute(
            """INSERT INTO inventory (guild_id, user_id, item_id, quantity)
               VALUES (?,?,?,1)
               ON CONFLICT(guild_id, user_id, item_id) DO UPDATE SET quantity=quantity+1""",
            (interaction.guild_id, interaction.user.id, item_id),
        )
        if item["role_id"]:
            role = interaction.guild.get_role(item["role_id"])
            if role:
                await interaction.user.add_roles(role, reason="Shop purchase")
        await interaction.response.send_message(
            embed=success(f"Purchased **{item['name']}** for **{item['price']:,}** coins! ✅")
        )

    @app_commands.command(name="sell", description="Sell an item from your inventory")
    async def sell(self, interaction: discord.Interaction, item_id: int):
        inv = await db.fetchone(
            "SELECT * FROM inventory WHERE guild_id=? AND user_id=? AND item_id=?",
            (interaction.guild_id, interaction.user.id, item_id),
        )
        if not inv or inv["quantity"] < 1:
            return await interaction.response.send_message(embed=error("You don't own that item."), ephemeral=True)
        item = await db.fetchone("SELECT * FROM shop_items WHERE id=?", (item_id,))
        if not item:
            return await interaction.response.send_message(embed=error("Item not found."), ephemeral=True)
        sell_price = item["price"] // 2
        if inv["quantity"] <= 1:
            await db.execute(
                "DELETE FROM inventory WHERE guild_id=? AND user_id=? AND item_id=?",
                (interaction.guild_id, interaction.user.id, item_id),
            )
        else:
            await db.execute(
                "UPDATE inventory SET quantity=quantity-1 WHERE guild_id=? AND user_id=? AND item_id=?",
                (interaction.guild_id, interaction.user.id, item_id),
            )
        await db.update_wallet(interaction.guild_id, interaction.user.id, sell_price)
        await interaction.response.send_message(
            embed=success(f"Sold **{item['name']}** for **{sell_price:,}** coins.")
        )

    @app_commands.command(name="inventory", description="View your inventory")
    async def inventory(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        inv = await db.fetchall(
            "SELECT i.*, s.name, s.price FROM inventory i JOIN shop_items s ON i.item_id=s.id WHERE i.guild_id=? AND i.user_id=?",
            (interaction.guild_id, target.id),
        )
        if not inv:
            return await interaction.response.send_message(embed=error(f"{target.mention} has an empty inventory."))
        embed = discord.Embed(title=f"🎒 {target.display_name}'s Inventory", colour=config.COLOUR_ECONOMY)
        for item in inv:
            embed.add_field(name=item["name"], value=f"Qty: {item['quantity']}", inline=True)
        await interaction.response.send_message(embed=embed)

    # ── Leaderboard ───────────────────────────────────────────────────────────

    @app_commands.command(name="richest", description="View the richest members")
    async def richest(self, interaction: discord.Interaction):
        rows = await db.fetchall(
            "SELECT user_id, wallet+bank AS total FROM economy WHERE guild_id=? ORDER BY total DESC LIMIT 10",
            (interaction.guild_id,),
        )
        embed = discord.Embed(title="🏆 Richest Members", colour=config.COLOUR_ECONOMY)
        for i, row in enumerate(rows, 1):
            member = interaction.guild.get_member(row["user_id"])
            name = member.display_name if member else f"User {row['user_id']}"
            embed.add_field(name=f"#{i} {name}", value=f"{row['total']:,} coins", inline=False)
        await interaction.response.send_message(embed=embed)

    # ── Admin Commands ────────────────────────────────────────────────────────

    @app_commands.command(name="addmoney", description="[Admin] Add money to a member")
    @app_commands.default_permissions(administrator=True)
    async def addmoney(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        await db.update_wallet(interaction.guild_id, member.id, amount)
        await interaction.response.send_message(
            embed=success(f"Added **{amount:,}** coins to {member.mention}.")
        )

    @app_commands.command(name="removemoney", description="[Admin] Remove money from a member")
    @app_commands.default_permissions(administrator=True)
    async def removemoney(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        await db.update_wallet(interaction.guild_id, member.id, -amount)
        await interaction.response.send_message(
            embed=success(f"Removed **{amount:,}** coins from {member.mention}.")
        )

    @app_commands.command(name="addshopitem", description="[Admin] Add an item to the shop")
    @app_commands.default_permissions(administrator=True)
    async def addshopitem(self, interaction: discord.Interaction, name: str, price: int,
                          description: str = "", role: discord.Role = None, stock: int = -1):
        await db.execute(
            "INSERT INTO shop_items (guild_id, name, description, price, role_id, stock) VALUES (?,?,?,?,?,?)",
            (interaction.guild_id, name, description, price, role.id if role else None, stock),
        )
        await interaction.response.send_message(embed=success(f"Added **{name}** to the shop for **{price:,}** coins."))

    @app_commands.command(name="removeshopitem", description="[Admin] Remove an item from the shop")
    @app_commands.default_permissions(administrator=True)
    async def removeshopitem(self, interaction: discord.Interaction, item_id: int):
        await db.execute("DELETE FROM shop_items WHERE id=? AND guild_id=?", (item_id, interaction.guild_id))
        await interaction.response.send_message(embed=success(f"Removed item #{item_id} from the shop."))


async def setup(bot):
    await bot.add_cog(Economy(bot))
