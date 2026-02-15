import discord
from discord.ext import commands
import asyncio
import json
import os
import re

TOKEN = os.getenv("TOKEN")
CONFIG_FILE = "config.json"

# ================= CONFIG =================

def load_config():
    if not os.path.exists(CONFIG_FILE):
        return {}
    with open(CONFIG_FILE, "r") as f:
        return json.load(f)

def save_config():
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=4)

config = load_config()

def get_conf(guild_id, key, default=None):
    return config.get(str(guild_id), {}).get(key, default)

def set_conf(guild_id, key, value):
    guild_id = str(guild_id)
    config.setdefault(guild_id, {})[key] = value
    save_config()

# ================= BOT =================

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

invite_regex = re.compile(r"(https?://)?(www\.)?(discord\.gg|discord\.com/invite)/[A-Za-z0-9]+")

# ================= VIEWS =================

class CloseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="🔒 Close Ticket",
        style=discord.ButtonStyle.red,
        custom_id="close_ticket_button"
    )
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Closing in 3 seconds...", ephemeral=True)
        await asyncio.sleep(3)
        await interaction.channel.delete()


class ApprovalView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="✅ Approve",
        style=discord.ButtonStyle.green,
        custom_id="approve_partner_button"
    )
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):

        guild = interaction.guild
        channel_id = interaction.channel.id

        tier = get_conf(guild.id, f"ticket_{channel_id}")
        saved_text = get_conf(guild.id, f"text_{channel_id}")

        basic_channel = guild.get_channel(get_conf(guild.id, "basic_channel"))
        elite_channel = guild.get_channel(get_conf(guild.id, "elite_channel"))
        vip_channel = guild.get_channel(get_conf(guild.id, "vip_channel"))
        log_channel = guild.get_channel(get_conf(guild.id, "log_channel"))

        if not saved_text:
            await interaction.response.send_message("No saved text found.", ephemeral=True)
            return

        clean_text = saved_text.replace("@everyone", "").replace("@here", "").strip()

        if tier == "Basic":
            tag_line = ""
            target_channel = basic_channel
        elif tier == "Elite":
            tag_line = "@here"
            target_channel = elite_channel
        else:
            tag_line = "@everyone @here"
            target_channel = vip_channel

        if not target_channel:
            await interaction.response.send_message("Target channel not set.", ephemeral=True)
            return

        final_message = f"{clean_text}\n\n{tag_line}" if tag_line else clean_text

        await target_channel.send(final_message)

        if log_channel:
            embed = discord.Embed(
                title="Partnership Approved",
                color=discord.Color.green()
            )
            embed.add_field(name="Approved By", value=interaction.user.mention)
            embed.add_field(name="Tier", value=tier)
            embed.add_field(name="Channel", value=target_channel.mention)
            await log_channel.send(embed=embed)

        await interaction.response.send_message("Approved. Closing ticket...", ephemeral=True)
        await asyncio.sleep(3)
        await interaction.channel.delete()

    @discord.ui.button(
        label="❌ Reject",
        style=discord.ButtonStyle.red,
        custom_id="reject_partner_button"
    )
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):

        log_channel = interaction.guild.get_channel(
            get_conf(interaction.guild.id, "log_channel")
        )

        if log_channel:
            embed = discord.Embed(
                title="Partnership Rejected",
                color=discord.Color.red()
            )
            embed.add_field(name="Rejected By", value=interaction.user.mention)
            await log_channel.send(embed=embed)

        await interaction.response.send_message("Rejected. Closing ticket...", ephemeral=True)
        await asyncio.sleep(3)
        await interaction.channel.delete()


class TicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="🤝 Open Partnership Ticket",
        style=discord.ButtonStyle.green,
        custom_id="open_ticket_button"
    )
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):

        guild = interaction.guild

        category = discord.utils.get(guild.categories, name="Partnership Tickets")
        if not category:
            category = await guild.create_category("Partnership Tickets")

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True),
            guild.me: discord.PermissionOverwrite(view_channel=True),
        }

        channel = await guild.create_text_channel(
            f"partner-{interaction.user.name}",
            category=category,
            overwrites=overwrites
        )

        ticket_message = get_conf(
            guild.id,
            "ticket_message",
            "Hello {user}, please send your invite link.\n{staff}"
        )

        staff_role_id = get_conf(guild.id, "staff_role")
        staff_mention = f"<@&{staff_role_id}>" if staff_role_id else ""

        ticket_message = ticket_message.replace("{user}", interaction.user.mention)
        ticket_message = ticket_message.replace("{staff}", staff_mention)

        embed = discord.Embed(
            description=ticket_message,
            color=discord.Color.green()
        )

        await channel.send(embed=embed, view=CloseView())

        auto_dm_text = get_conf(
            guild.id,
            "auto_dm_text",
            "Hello {user}, your partnership ticket has been created."
        )

        auto_dm_text = auto_dm_text.replace("{user}", interaction.user.name)

        try:
            await interaction.user.send(auto_dm_text)
        except:
            pass

        await interaction.response.send_message(
            f"Ticket created: {channel.mention}",
            ephemeral=True
        )

# ================= SETUP HOOK (FIX FOR RAILWAY) =================

async def setup_hook():
    bot.add_view(TicketView())
    bot.add_view(CloseView())
    bot.add_view(ApprovalView())

bot.setup_hook = setup_hook

# ================= READY =================

@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user} (ID: {bot.user.id})")
    print("Persistent views loaded successfully.")

# ================= PARTNERSHIP SYSTEM =================

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if message.channel.name.startswith("partner-"):

        guild = message.guild
        channel_id = message.channel.id

        if not get_conf(guild.id, f"ticket_{channel_id}"):

            match = invite_regex.search(message.content)
            if not match:
                await message.channel.send("Send valid invite link.")
                return

            try:
                invite = await bot.fetch_invite(match.group(0), with_counts=True)
            except:
                await message.channel.send("Invalid invite link.")
                return

            members = invite.approximate_member_count

            basic_min = get_conf(guild.id, "basic_min", 0)
            basic_max = get_conf(guild.id, "basic_max", 1000)
            elite_min = get_conf(guild.id, "elite_min", 1001)
            elite_max = get_conf(guild.id, "elite_max", 4999)

            if basic_min <= members <= basic_max:
                tier = "Basic"
            elif elite_min <= members <= elite_max:
                tier = "Elite"
            else:
                tier = "VIP"

            set_conf(guild.id, f"ticket_{channel_id}", tier)

            await message.channel.send(
                "**Link verified successfully. Now send your server text together with the link in one message.**"
            )
            return

        if message.content and not message.attachments:
            set_conf(guild.id, f"text_{channel_id}", message.content)
            await message.channel.send(
                "**Done. Now send a screenshot proving you posted our text and wait for verification.**"
            )
            return

        if message.attachments:
            saved_text = get_conf(guild.id, f"text_{channel_id}")
            if not saved_text:
                await message.channel.send("Send text first.")
                return

            embed = discord.Embed(
                title="Staff Approval Needed",
                description="Review this partnership.",
                color=discord.Color.orange()
            )

            embed.add_field(name="Text", value=saved_text[:1000], inline=False)
            embed.set_image(url=message.attachments[0].url)

            await message.channel.send(embed=embed, view=ApprovalView())

    await bot.process_commands(message)

# ================= ADMIN COMMANDS =================

@bot.command()
@commands.has_permissions(administrator=True)
async def setstaffrole(ctx, role: discord.Role):
    set_conf(ctx.guild.id, "staff_role", role.id)
    await ctx.send("Staff role set.")

@bot.command()
@commands.has_permissions(administrator=True)
async def setbasicchannel(ctx, channel: discord.TextChannel):
    set_conf(ctx.guild.id, "basic_channel", channel.id)
    await ctx.send("Basic channel set.")

@bot.command()
@commands.has_permissions(administrator=True)
async def setelitechannel(ctx, channel: discord.TextChannel):
    set_conf(ctx.guild.id, "elite_channel", channel.id)
    await ctx.send("Elite channel set.")

@bot.command()
@commands.has_permissions(administrator=True)
async def setvipchannel(ctx, channel: discord.TextChannel):
    set_conf(ctx.guild.id, "vip_channel", channel.id)
    await ctx.send("VIP channel set.")

@bot.command()
@commands.has_permissions(administrator=True)
async def setlogchannel(ctx, channel: discord.TextChannel):
    set_conf(ctx.guild.id, "log_channel", channel.id)
    await ctx.send("Log channel set.")

@bot.command()
@commands.has_permissions(administrator=True)
async def setbasicrange(ctx, min_members: int, max_members: int):
    set_conf(ctx.guild.id, "basic_min", min_members)
    set_conf(ctx.guild.id, "basic_max", max_members)
    await ctx.send("Basic range updated.")

@bot.command()
@commands.has_permissions(administrator=True)
async def seteliterange(ctx, min_members: int, max_members: int):
    set_conf(ctx.guild.id, "elite_min", min_members)
    set_conf(ctx.guild.id, "elite_max", max_members)
    await ctx.send("Elite range updated.")

@bot.command()
@commands.has_permissions(administrator=True)
async def setpaneltext(ctx, *, text):
    set_conf(ctx.guild.id, "panel_text", text)
    await ctx.send("Panel text updated.")

@bot.command()
@commands.has_permissions(administrator=True)
async def setticketmsg(ctx, *, text):
    set_conf(ctx.guild.id, "ticket_message", text)
    await ctx.send("Ticket message updated.")

@bot.command()
@commands.has_permissions(administrator=True)
async def setautodm(ctx, *, text):
    set_conf(ctx.guild.id, "auto_dm_text", text)
    await ctx.send("Auto DM text updated.")

@bot.command()
@commands.has_permissions(administrator=True)
async def sendpanel(ctx):
    embed = discord.Embed(
        description=get_conf(ctx.guild.id, "panel_text",
                             "Click below to open a ticket."),
        color=discord.Color.green()
    )
    await ctx.send(embed=embed, view=TicketView())

# ================= RUN =================

if not TOKEN:
    raise RuntimeError("TOKEN not set in Railway variables.")

bot.run(TOKEN)
