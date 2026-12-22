import discord
from discord.ext import commands
from discord import app_commands
import os

TOKEN = os.environ["DISCORD_TOKEN"]
TICKET_CATEGORY_NAME = "🎫 TICKET ACO"
STAFF_ROLE_NAME = "Staff"
MEMBER_ROLE_NAME = "Membre"
ROLE_EMOJI = "🛒"

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.reactions = True
bot = commands.Bot(command_prefix="!", intents=intents)

role_message_id = None

class TicketButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    @discord.ui.button(label="📩 Ouvrir un ticket", style=discord.ButtonStyle.green, custom_id="open_ticket")
    async def open_ticket(self, interaction, button):
        guild = interaction.guild
        for channel in guild.text_channels:
            if channel.name == f"ticket-{interaction.user.name.lower().replace(' ', '-')}":
                await interaction.response.send_message(f"❌ Tu as déjà un ticket ouvert : {channel.mention}", ephemeral=True)
                return
        category = discord.utils.get(guild.categories, name=TICKET_CATEGORY_NAME)
        if not category:
            category = await guild.create_category(TICKET_CATEGORY_NAME)
        staff_role = discord.utils.get(guild.roles, name=STAFF_ROLE_NAME)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
        }
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True)
        ticket_channel = await category.create_text_channel(name=f"ticket-{interaction.user.name.lower()}", overwrites=overwrites)
        embed = discord.Embed(title="🎟️ Ticket ouvert", description=f"Bienvenue {interaction.user.mention} !\n\nDécris ta demande ici, un membre du staff te répondra.\n\nClique sur 🔒 pour fermer le ticket.", color=discord.Color.green())
        embed.set_footer(text="CPL ACO - Ticket System")
        await ticket_channel.send(embed=embed, view=CloseTicketButton())
        await interaction.response.send_message(f"✅ Ticket créé : {ticket_channel.mention}", ephemeral=True)

class CloseTicketButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
    @discord.ui.button(label="🔒 Fermer le ticket", style=discord.ButtonStyle.red, custom_id="close_ticket")
    async def close_ticket(self, interaction, button):
        embed = discord.Embed(title="🔒 Ticket fermé", description=f"Ticket fermé par {interaction.user.mention}.\nCe salon sera supprimé dans 5 secondes.", color=discord.Color.red())
        await interaction.response.send_message(embed=embed)
        import asyncio
        await asyncio.sleep(5)
        await interaction.channel.delete()

@bot.command(name="ticket")
@commands.has_permissions(administrator=True)
async def setup_ticket(ctx):
    embed = discord.Embed(title="🎫 Système de Tickets - CPL ACO", description="Besoin d'aide ? Clique sur le bouton ci-dessous pour ouvrir un ticket privé.\n\nUn membre du staff te répondra dès que possible.", color=discord.Color.blue())
    embed.set_footer(text="CPL ACO")
    await ctx.message.delete()
    await ctx.send(embed=embed, view=TicketButton())

@bot.command(name="roles")
@commands.has_permissions(administrator=True)
async def setup_roles(ctx):
    global role_message_id
    embed = discord.Embed(title="👑 Sélection des rôles", description=f"Veuillez choisir votre rôle :\n\n{ROLE_EMOJI} — **CART**\n\nClique sur l'emoji pour obtenir le rôle • Reclique pour le retirer", color=discord.Color.purple())
    embed.set_footer(text="CPL ACO")
    await ctx.message.delete()
    msg = await ctx.send(embed=embed)
    await msg.add_reaction(ROLE_EMOJI)
    role_message_id = msg.id

@bot.event
async def on_raw_reaction_add(payload):
    if payload.member.bot:
        return
    if str(payload.emoji) == ROLE_EMOJI:
        guild = bot.get_guild(payload.guild_id)
        role = discord.utils.get(guild.roles, name=MEMBER_ROLE_NAME)
        if role:
            await payload.member.add_roles(role)

@bot.event
async def on_raw_reaction_remove(payload):
    guild = bot.get_guild(payload.guild_id)
    member = await guild.fetch_member(payload.user_id)
    if member.bot:
        return
    if str(payload.emoji) == ROLE_EMOJI:
        role = discord.utils.get(guild.roles, name=MEMBER_ROLE_NAME)
        if role:
            await member.remove_roles(role)

@bot.tree.command(name="ticket", description="Envoie le panel de tickets")
@app_commands.checks.has_permissions(administrator=True)
async def slash_ticket(interaction):
    embed = discord.Embed(title="🎫 Système de Tickets - CPL ACO", description="Besoin d'aide ? Clique sur le bouton ci-dessous pour ouvrir un ticket privé.\n\nUn membre du staff te répondra dès que possible.", color=discord.Color.blue())
    embed.set_footer(text="CPL ACO")
    await interaction.response.send_message(embed=embed, view=TicketButton())

@bot.event
async def on_ready():
    bot.add_view(TicketButton())
    bot.add_view(CloseTicketButton())
    await bot.tree.sync()
    print(f"✅ Bot connecté en tant que {bot.user}")

bot.run(TOKEN)
